from __future__ import annotations
import cv2
import os
import numpy as np
import Contour
import Config
from scipy.stats import norm
from sklearn.metrics import mean_squared_error
from Utils import transform_line, disk_kernel
from ProgressReporter import ProgressReporter, StatusCallback, ProgressCallback, default_status_callback, default_progress_callback

class ProbeElement:

    def __init__(self, image_path: str, load_incident: bool, rotation_table_angle: float, is_rectified: bool):
        # hdf5 mode (load images in Probe class)
        if image_path == "":
            return
        
        self.element_name = os.path.splitext(os.path.basename(image_path))[0]
        # Read file rotate 90° CW
        self.image_gray = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        if not is_rectified:
            self.image_gray = cv2.rotate(self.image_gray, cv2.ROTATE_90_CLOCKWISE)
        #self.image_bgr = cv2.cvtColor(self.image_gray.copy(), cv2.COLOR_GRAY2BGR)
        self.loff_thresh = 0

        if load_incident:
            # load incident light image
            image_lon_path = image_path.replace("Loff", "Lon")
            if not os.path.isfile(image_lon_path):
                raise Exception("Could not find incident light image: " + image_lon_path)
            self.image_lon_gray = cv2.imread(image_lon_path, cv2.IMREAD_GRAYSCALE)
            if not is_rectified:
                self.image_lon_gray = cv2.rotate(self.image_lon_gray, cv2.ROTATE_90_CLOCKWISE)
            #self.image_lon_bgr = cv2.cvtColor(self.image_lon_gray.copy(), cv2.COLOR_GRAY2BGR)

        if Config.SAVE_INTERMEDIATE:
            self.intermediate_path = "out/" + self.element_name + "/"
            os.makedirs(self.intermediate_path, exist_ok=True)

        self.rotation_table_angle = rotation_table_angle

    def convert_to_binary(self, status_callback: StatusCallback = default_status_callback):
        if self.loff_thresh == 0:
            # The background noise has a Gaussian distribution, so we're fitting a Gaussian to the histogram
            hist = cv2.calcHist([self.image_gray], [0], None, [256], [0, 256])
            hist = hist / hist.sum()
            hist = hist.flatten()
            best_fit = None
            lowest_mse = float('inf')
            # iterate over windows of the histogram
            window_size = 20
            for start in range(0, 256 - window_size):
                end = start + window_size
                # Approximate data points
                x = np.arange(start, end)
                y = hist[start:end]
                weights = (y * 1000).astype(int) 
                # skip invalid windows
                if weights[len(y)//2] == 0:
                    continue
                # Fit a Gaussian to the window
                mu, std = norm.fit(np.repeat(x, weights))
                fitted_y = norm.pdf(x, mu, std)
                fitted_y /= fitted_y.sum()
                # find the best Gaussian fit
                mse = mean_squared_error(y, fitted_y)
                if mse < lowest_mse:
                    lowest_mse = mse
                    best_fit = {'start': start, 'end': end, 'mu': mu, 'std': std, 'mse': mse}
            self.loff_thresh = int(best_fit['mu'] - 2 * best_fit['std'])

        t = cv2.threshold(self.image_gray, self.loff_thresh, 255, cv2.THRESH_BINARY_INV)[1]


        if Config.SAVE_INTERMEDIATE:
            cv2.imwrite(self.intermediate_path + "mask0_" + self.element_name + ".png", t)

        # clean up any remaining noise
        t = cv2.morphologyEx(t, cv2.MORPH_CLOSE, disk_kernel(3))
        t = cv2.morphologyEx(t, cv2.MORPH_OPEN, disk_kernel(7))
        
        # # invert image
        # self.image_binary = t
        # if Config.SAVE_INTERMEDIATE:
        #     cv2.imwrite(self.intermediate_path + "mask_" + self.element_name + ".png", self.image_binary)
        
        # keep only the largest contour
        contours, _ = cv2.findContours(t, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if len(contours) == 0:
            raise Exception("No contours found in binary image.")
        max_contour = max(contours, key=cv2.contourArea)
        self.contour = max_contour
        self.image_binary = np.zeros_like(self.image_gray)
        cv2.drawContours(self.image_binary, [max_contour], -1, 255, thickness=cv2.FILLED)


        if Config.SAVE_INTERMEDIATE:
            cv2.imwrite(self.intermediate_path + "mask_" + self.element_name + ".png", self.image_binary)

        
    def even_out_incident_background(self):
        if not hasattr(self, 'image_binary'):
            raise Exception("Binary image is not set. Call convert_to_binary() first.")
        # replace background color in incident images with average background color
        if hasattr(self, 'image_lon_gray'):
            # compute average background color
            bg = np.mean(self.image_lon_gray[self.image_binary == 0])
            self.image_lon_gray[self.image_binary == 0] = bg

            if Config.SAVE_INTERMEDIATE:
                cv2.imwrite(self.intermediate_path + "bg_lon_" + self.element_name + ".png", self.image_lon_gray)

    
    def compute_contour(self, contour_type: Contour.ContourType = Contour.ContourType.Line):
        if not hasattr(self, 'image_binary'):
            raise Exception("Binary image is not set. Call convert_to_binary() first.")
        contour, self.contour_image, self.rect = Contour.compute_and_draw(self.image_binary, contour_type)
        if Config.SAVE_INTERMEDIATE:
            cv2.imwrite(self.intermediate_path + "contour_" + self.element_name + ".png", self.contour_image)
        return contour
    
    def compute_silhouette(self, status_callback: StatusCallback = default_status_callback):
        if not hasattr(self, 'image_binary'):
            raise Exception("Binary image is not set. Call convert_to_binary() first.")
        bin = cv2.morphologyEx(self.image_binary, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 10)))
        bin = cv2.morphologyEx(bin, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 20)))

        contour = Contour.compute(bin)
        
        # initialize 3xROWS np array
        nrows = self.image_binary.shape[0]
        a = np.zeros((nrows, 3), dtype=np.uint32)

        contour_rows = {}
        for i in range(contour.shape[0]):
            row = contour[i, 0, 1]
            x = contour[i, 0, 0]
            if row in contour_rows:
                contour_rows[row].append(x)
            else:
                contour_rows[row] = [x]
        
        for i in range(nrows):
            if i in contour_rows:
                a[i, 0] = i
                a[i, 1] = min(contour_rows[i])
                a[i, 2] = max(contour_rows[i])
        
        self.silhouette = a


    def compute_mid_points_and_axis_iterative(self, lower_obj_boundary: int, upper_obj_boundary: int):
        # first iteration
        self.compute_mid_points_and_axis(lower_obj_boundary, upper_obj_boundary)

        # rectify binary image and repeat midpoints computation
        alpha_local = np.degrees(-np.arctan(self.m))
        center = (self.image_binary.shape[0]/2, self.image_binary.shape[1]/2)
        rot_mat = cv2.getRotationMatrix2D(center=center, angle=alpha_local, scale=1)
        
        image_binary_tmp = cv2.warpAffine(self.image_binary, rot_mat, (self.image_binary.shape[1], self.image_binary.shape[0]),
                                    flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, 
                                    borderValue=(0, 0, 0))
        self.contour = Contour.compute(image_binary_tmp)

        # no need to save mid points for second iteration
        do_save_intermediate = Config.SAVE_INTERMEDIATE
        Config.SAVE_INTERMEDIATE = False
        self.compute_mid_points_and_axis(lower_obj_boundary, upper_obj_boundary)
        Config.SAVE_INTERMEDIATE = do_save_intermediate

        # rotate m,b to original orientation
        roti_mat = cv2.getRotationMatrix2D(center=center, angle=-alpha_local, scale=1)
        m, b = transform_line(self.m, self.b, roti_mat)
        self.m = m
        self.b = b


    def compute_mid_points_and_axis(self, lower_obj_boundary: int, upper_obj_boundary: int):
        if not hasattr(self, 'contour'):
            raise Exception("Specimen contour is not set. Call convert_to_binary() first.")
        self.mid_points = []
        self.sumX = 0.0
        self.sumY = 0.0
        self.sumXX = 0.0
        self.sumXY = 0.0

        contour_rows = {}

        for i in range(self.contour.shape[0]):
            row = self.contour[i, 0, 1]
            x = self.contour[i, 0, 0]
            if row in contour_rows:
                contour_rows[row].append(x)
            else:
                contour_rows[row] = [x]
        
        self.mid_points = []
        nrows = self.image_gray.shape[0]
        ncols = self.image_gray.shape[1]

        # Clear image to draw midpoints
        if Config.SAVE_INTERMEDIATE:
            _, contour_img, _ = Contour.compute_and_draw(self.image_binary, Contour.ContourType.Line)
            midpoints_image = cv2.cvtColor(contour_img, cv2.COLOR_GRAY2BGR)

        # Iterate over image rows
        for i0 in range(nrows - lower_obj_boundary, nrows - upper_obj_boundary, -1):
            left_pt = min(contour_rows[i0])
            right_pt = max(contour_rows[i0])

            # Store and draw midpoints
            if left_pt != right_pt:
                midpoint_x = left_pt + (right_pt - left_pt) / 2.0
                self.mid_points.append((i0, midpoint_x))

                # Draw midpoints
                if Config.SAVE_INTERMEDIATE:
                    if int(midpoint_x) == midpoint_x:
                        midpoints_image[i0, int(midpoint_x)] = (0, 0, 255)
                    else:
                        midpoints_image[i0, int(midpoint_x)] = (0, 0, 255)
                        midpoints_image[i0, int(midpoint_x) + 1] = (0, 0, 255)

        # compute linear least squares coeffs
        for pnt in self.mid_points:
            self.sumX += pnt[0]
            self.sumY += pnt[1]
            self.sumXX += pnt[0] * pnt[0]
            self.sumXY += pnt[0] * pnt[1]

        num_points = len(self.mid_points)
        self.m = (num_points * self.sumXY - self.sumX * self.sumY) / (num_points * self.sumXX - self.sumX * self.sumX)
        self.b = (self.sumY - self.m * self.sumX) / num_points

        # draw m,b line on image
        if Config.SAVE_INTERMEDIATE:
            for i in range(nrows):
                x = int(i * self.m + self.b)
                if 0 <= x < ncols:
                    midpoints_image[i, x] = (255, 0, 0)


        # save midpoints image
        if Config.SAVE_INTERMEDIATE:
            cv2.imwrite(self.intermediate_path + "midpoints_" + self.element_name + ".png", midpoints_image)



    def compute_local_setup_axis(self, next_probe_element: ProbeElement):
        sumX = self.sumX + next_probe_element.sumX
        sumY = self.sumY + next_probe_element.sumY
        sumXX = self.sumXX + next_probe_element.sumXX
        sumXY = self.sumXY + next_probe_element.sumXY
        num_points = len(self.mid_points) + len(next_probe_element.mid_points)
        m = (num_points * sumXY - sumX * sumY) / (num_points * sumXX - sumX * sumX)
        b = (sumY - m * sumX) / num_points
        return m, b
    
    def determine_specimen_angle(self, m_setup_global: float):
        return np.arctan(-(m_setup_global - self.m) / (1 + m_setup_global * self.m)) * 180 / np.pi
    
    def warp_images(self, mat: np.ndarray, bbox: np.ndarray):
        self.image_gray = cv2.warpAffine(self.image_gray, mat, (self.image_gray.shape[1], self.image_gray.shape[0]),
                                           flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, 
                                           borderValue=(50, 50, 50))
        self.image_gray = self.image_gray[bbox[1]:bbox[3], bbox[0]:bbox[2]]
        if hasattr(self, 'image_lon_gray'):
            self.image_lon_gray = cv2.warpAffine(self.image_lon_gray, mat, (self.image_lon_gray.shape[1], self.image_lon_gray.shape[0]),
                                                flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT,
                                                borderValue=(255, 255, 255))
            self.image_lon_gray = self.image_lon_gray[bbox[1]:bbox[3], bbox[0]:bbox[2]]

        self.convert_to_binary()
        # self.image_binary = self.image_binary[bbox[1]:bbox[3], bbox[0]:bbox[2]]

    
    