import cv2
import numpy as np
import os
import re
from tqdm import tqdm
from ProbeElement import ProbeElement
from Probe import Probe
import Config
from Utils import transform_line
from scipy.optimize import curve_fit
from ProgressReporter import ProgressReporter, StatusCallback, ProgressCallback, default_status_callback, default_progress_callback


TAN_LIM = 50000

def tangent_func(x, A, omega, phi, C):
    return np.clip(A * np.tan(omega * x + phi) + C, -TAN_LIM, TAN_LIM)

def initial_tan_guess(inter_xs, inter_ys):
    # angular frequency omega (should be 1 or -1)
    # check if rotated clockwise or counter clockwise 
    direction = 0
    for i in range(len(inter_ys)-1):
        delta = inter_ys[i+1] - inter_ys[i]
        if delta > 0: direction += 1
        if delta < 0: direction -= 1
    if direction > 0:
        omega = 1
    else:
        omega = -1
    # mean level C
    C = np.median(inter_ys)
    detrended = inter_ys - C
    # phase shift phi
    idx_min = np.argmin(np.abs(detrended))
    phi = inter_xs[idx_min]
    while phi > np.pi * 0.5:
        phi -= np.pi
    # Amplitude A
    dx = inter_xs[1] - inter_xs[0]
    A = detrended[(idx_min+1)%len(detrended)] / np.tan(phi + omega * dx)
    bounds = ([A-abs(A/2), omega-0.0000001, phi-0.1, C-abs(C/2)], [A+abs(A/2), omega+0.0000001, phi+0.1, C+abs(C/2)])
    return (A, omega, phi, C), bounds


class ProbeRectifier:
    def __init__(self, probe: Probe):
        self.probe = probe

    def set_parameters(self, lower, upper):
        self.lower_obj_boundary = lower
        self.upper_obj_boundary = upper
        
    def prepare_for_warping(self, status_callback: StatusCallback = default_status_callback, progress_callback: ProgressCallback = default_progress_callback):
        for probe_element in ProgressReporter(self.probe.elements, desc="ProbeRectifier::Binarization, Contouring, Midpoints, Object Axis", progress_callback=progress_callback):
            probe_element.convert_to_binary(status_callback)
            probe_element.compute_mid_points_and_axis_iterative(self.lower_obj_boundary, self.upper_obj_boundary)

        num_elements = len(self.probe.elements)

        # compute global setup axis
        half_point_index = int(num_elements / 2)
        self.m_setup_global = 0
        self.b_setup_global = 0
        for i in range(half_point_index):
            m, b = self.probe.elements[i].compute_local_setup_axis(self.probe.elements[i+half_point_index])
            self.m_setup_global += m
            self.b_setup_global += b
        self.m_setup_global /= half_point_index
        self.b_setup_global /= half_point_index

        print("Global setup axis: y = %f * x + %f" % (self.m_setup_global, self.b_setup_global))

    def compute_global_bounding_box(self, transform_matrices):
        # find bounding box of all images after warping
        x_crop, y_crop = 0, 0
        for i,elem in enumerate(self.probe.elements):
            # compute bounding box of warped image
            h, w = elem.image_gray.shape[:2]
            corners = np.array([[0, 0], [w, 0], [w, h], [0, h]])
            corners = np.append(corners, np.ones((corners.shape[0], 1)), axis=1)
            warped_corners = (transform_matrices[i] @ corners.T).T
            x_crop = max(x_crop, warped_corners[0, 0], warped_corners[3, 0])
            x_crop = max(x_crop, w - warped_corners[1, 0], w - warped_corners[2, 0])
            y_crop = max(y_crop, warped_corners[0, 1], warped_corners[1, 1])
            y_crop = max(y_crop, h - warped_corners[2, 1], h - warped_corners[3, 1])
        return int(x_crop), int(y_crop)

    def rectify(self, status_callback: StatusCallback = default_status_callback, progress_callback: ProgressCallback = default_progress_callback):
        if self.m_setup_global is None:
            raise Exception("prepare_for_warping must be called before rectify")

        m_global = self.m_setup_global
        b_global = self.b_setup_global

        # straighten global axis
        alpha_global = -np.arctan(m_global)
        center = (self.probe.elements[0].image_gray.shape[0]/2, self.probe.elements[0].image_gray.shape[1]/2)
        rot_mat = cv2.getRotationMatrix2D(center=center, angle=np.degrees(alpha_global), scale=1) 
        m_global, b_global = transform_line(m_global, b_global, rot_mat)
        if abs(m_global) > 0.000000001:
            print("sanity check for global axis rotation correction failed", m_global, b_global)
            return
        print("global axis",m_global, b_global)
        
        # transformation matrices
        global_rot_mat = np.append(rot_mat, np.array([[0, 0, 1]]), axis=0)
        translation_mats = []
        rotation_mats = []
        warp_mats = []
        center_mats = []
        
        # rotate all images such that global axis is straight 
        # and compute intersection points between global and local axes
        table_angles = []
        intersection_heights = []
        for i,elem in enumerate(self.probe.elements):
            m, b = transform_line(elem.m, elem.b, rot_mat)
            elem.m = m
            elem.b = b
            # compute intersection point of global and local axis
            rotX = (b - b_global) / (m_global - m)
            rotY = m_global * rotX + b_global
            table_angles.append(elem.rotation_table_angle)
            intersection_heights.append(rotX)

            # sanity check: all rotY should be equal to b_global
            if abs(rotY - b_global) > 0.5:
                status_callback("sanity check for global axis rotation correction failed %f %f %f" % (i, rotY, b_global))
                return
            
        # fit tangent function to intersection heights
        table_angles = np.array(table_angles)
        intersection_heights = np.clip(np.array(intersection_heights), -TAN_LIM, TAN_LIM)
        initial_guess, bounds = initial_tan_guess(table_angles, intersection_heights)
        params, covariance = curve_fit(tangent_func, table_angles, intersection_heights, p0=initial_guess, bounds=bounds)
        A_fit, omega_fit, phi_fit, C_fit = params
        
        print("initial guess %f %f %f %f" % initial_guess)
        print("fitted params %f %f %f %f" % (A_fit, omega_fit, phi_fit, C_fit))
        
        # translation correction (merges intersection points of local axes and global axis)
        x_soll = b_global
        y_soll = C_fit
        print("intersection point", x_soll, y_soll)
        
        for i,elem in enumerate(self.probe.elements):
            t = x_soll - (elem.m * y_soll + elem.b)
            translate_mat = np.float32([[1, 0, t], [0, 1, 0]])
            m, b = transform_line(elem.m, elem.b, translate_mat)
            elem.m = m
            elem.b = b
            # make matrix homogeneous
            translate_mat = np.append(translate_mat, np.array([[0, 0, 1]]), axis=0)
            translation_mats.append(translate_mat)
            
            # sanity check: all intersection points should now be identical
            rotX = (b - b_global) / (m_global - m)
            rotY = m_global * rotX + b_global
            if abs(rotY - x_soll) > 0.5 or abs(rotX - y_soll) > 0.5:
                status_callback("sanity check for translation correction failed %f %f %f %f %f" % (i, rotY, x_soll, rotX, y_soll))
                return
        
        # find rotation circle radius
        radii = []
        for i,elem in enumerate(self.probe.elements):
            dx = elem.b - b_global
            angle = elem.rotation_table_angle - phi_fit
            r = dx / np.cos(angle)
            radii.append(r)
        radius = np.median(np.array(radii))
        print("rotation circle radius", radius)
        
        # rectify local axes by rotating them such that they are identical to global axis
        for i,elem in enumerate(self.probe.elements):
            alpha = -np.arctan(elem.m)
            rot_mat = cv2.getRotationMatrix2D(center=(x_soll, y_soll), angle=np.degrees(alpha), scale=1)
            m, b = transform_line(elem.m, elem.b, rot_mat)
            elem.m = m
            elem.b = b
            # make matrix homogeneous
            rot_mat = np.append(rot_mat, np.array([[0, 0, 1]]), axis=0)
            rotation_mats.append(rot_mat)
            
            # sanity check: local axis should be equal to global axis
            if abs(m - m_global) > 0.000001 or abs(b - b_global) > 0.5:
               status_callback("sanity check for local rotation correction failed %f %f %f" % (i, m, b))
               return
            
        # # warp
        # for i,elem in enumerate(self.probe.elements):
        #     angle = elem.rotation_table_angle - phi_fit
        #     dz = np.sin(angle) * radius
        #     h = y_soll
        #     d = np.sqrt(h*h + dz*dz)
        #     scale_y = d / h
        #     warp_mat = np.float32([[1, 0, 0], [0, scale_y, (1 - scale_y) * h]])
        #     m, b = transform_line(elem.m, elem.b, warp_mat)
        #     print("before", elem.m, elem.b, "after", m, b, "scale", scale_y, "trans", (1 - scale_y) * h)
        #     elem.m = m
        #     elem.b = b
        #     warp_mat = np.append(warp_mat, np.array([[0, 0, 1]]), axis=0)
        #     warp_mats.append(warp_mat)

        # center images horizontally
        for i,elem in enumerate(self.probe.elements):
            t = center[1] - b_global
            center_mat = np.float32([[1, 0, t], [0, 1, 0]])
            m, b = transform_line(elem.m, elem.b, center_mat)
            elem.m = m
            elem.b = b
            # make matrix homogeneous
            center_mat = np.append(center_mat, np.array([[0, 0, 1]]), axis=0)
            center_mats.append(center_mat)
            
            # sanity check: all local axis should be centered
            if abs(center[1] - b) > 0.5:
                status_callback("sanity check for centering failed %f %f %f %f" % (i, t, center[1], b))
                return

        # concatenate transformation matrices
        rectify_mats = []
        for i in range(len(self.probe.elements)):
            rectify_mats.append(center_mats[i] @ rotation_mats[i] @ translation_mats[i] @ global_rot_mat)
        
        # find bounding box of all images after warping
        x_crop, y_crop = self.compute_global_bounding_box(rectify_mats)

        # warp images
        # for i,elem in enumerate(ProgressReporter(self.probe.elements, desc="ProbeRectifier::Warping Images", progress_callback=progress_callback)):
        for i,elem in enumerate(self.probe.elements):
            mat = rectify_mats[i][0:2]
            h, w = elem.image_gray.shape[:2]
            elem.warp_images(mat, bbox=(x_crop, y_crop, w - x_crop, h - y_crop))

        self.probe.is_rectified = True

        if Config.SAVE_INTERMEDIATE:
            # save warped images
            for i,elem in enumerate(self.probe.elements):
                cv2.imwrite(os.path.join(Config.output_path, "rectified_" + elem.element_name + ".png"), elem.image_lon_gray)
                cv2.imwrite(os.path.join(Config.output_path, "rectified_" + elem.element_name + "_binary.png"), elem.image_binary)

    def symmetric_rectify(self, status_callback: StatusCallback = default_status_callback, progress_callback: ProgressCallback = default_progress_callback):
        if self.m_setup_global is None:
            raise Exception("prepare_for_warping must be called before rectify")
            
        m_global = self.m_setup_global
        b_global = self.b_setup_global

        # straighten global axis
        alpha_global = -np.arctan(m_global)
        center = (self.probe.elements[0].image_gray.shape[0]/2, self.probe.elements[0].image_gray.shape[1]/2)
        rot_mat = cv2.getRotationMatrix2D(center=center, angle=np.degrees(alpha_global), scale=1) 
        m_global, b_global = transform_line(m_global, b_global, rot_mat)
        if abs(m_global) > 0.000000001:
            print("sanity check for global axis rotation correction failed", m_global, b_global)
            return
        print("global axis",m_global, b_global)
        
        global_rot_mat = np.append(rot_mat, np.array([[0, 0, 1]]), axis=0)

        # center images horizontally
        t = center[1] - b_global
        center_mat = np.float32([[1, 0, t], [0, 1, 0]])
        # make matrix homogeneous
        center_mat = np.append(center_mat, np.array([[0, 0, 1]]), axis=0)

        # concatenate transformation matrices
        rectify_mat = center_mat @ global_rot_mat
        
        # find bounding box of all images after warping
        x_crop, y_crop = self.compute_global_bounding_box([rectify_mat] * len(self.probe.elements))

        # warp images
        for i,elem in enumerate(self.probe.elements):
            mat = rectify_mat[0:2]
            h, w = elem.image_gray.shape[:2]
            elem.warp_images(mat, bbox=(x_crop, y_crop, w - x_crop, h - y_crop))

        self.probe.is_rectified = True
        