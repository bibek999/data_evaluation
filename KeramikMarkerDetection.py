from functools import partial
import itertools
from typing import List, Tuple
import cv2
import numpy as np
from ProbeElement import ProbeElement
from Probe import Probe
from ProgressReporter import ProgressReporter, StatusCallback, ProgressCallback, default_status_callback, default_progress_callback
import Config
from itertools import chain

# Hough Circle Parameters to detect outer marker circle in the probe images
# Parameter tuning over scaler, avg_filter, canny_thres and acc_thres
hough_circle_params = {
    "scaler": 0.2,
    "avg_filter": 4,
    "canny_thres": 54,
    "radius": 100,
    "radius_offset": 40,
    "minDist": 100,
    "acc_thres": 22,
    "dp": 0.8,
}

def hough_circle(image, params):
    """
    Detect circles in an image using Hough Circle Transform with the given parameters.
    
    Args:
        image: Input image.
        params: Dictionary containing the parameters for Hough Circle detection.
    
    Returns:
        List of detected circles with evidence 1 -> [[x, y, radius, 1]].
    """

    # Parameters
    scaler = params["scaler"]
    avg_filter = params["avg_filter"]
    canny_thres = params["canny_thres"]
    radius = params["radius"] * scaler
    radius_offset = params["radius_offset"] * scaler
    minDist = params["minDist"] * scaler
    acc_thres = params["acc_thres"]
    dp = params["dp"]
    minRadius = radius - radius_offset
    maxRadius = radius + radius_offset

    # Image preprocessing
    img = cv2.resize(image, (0,0), fx=scaler, fy=scaler)
    kernel = np.ones((avg_filter,avg_filter),np.float32)/(avg_filter**2)
    img = cv2.filter2D(img,-1,kernel)

    # Circle detection
    circles = cv2.HoughCircles(image=img, method=cv2.HOUGH_GRADIENT, dp=dp, minDist=int(minDist), 
                               param1=int(canny_thres), param2=int(acc_thres), maxRadius=int(maxRadius), minRadius=int(minRadius))

    # If no circles found, return empty list
    if circles is None or circles.shape == (4,1):
        return []
    
    # Scale circles to original size and add evidence = 1
    circle = circles[0]/scaler
    circle = np.c_[circle, np.ones(circle.shape[0])]

    return circle
    

# Blob Detection parameters to detect inner black blob of the marker
blob_detection_params = {
    "scaler": 0.5,
    "avg_filter": 4,
    "minArea": 100,
    "maxArea": 1000,
    "minCircularity": 0.6,
    "minThreshold": 5,
}        

def blob_detection(image, params):
    """
    Detect blobs in an image using SimpleBlobDetector with the given parameters.
    
    Args:
        image: Input image.
        params: Dictionary containing the parameters for Blob detection.
    
    Returns:
        Best blob found with evidence 1 -> [[x, y, radius, 1]] or empty
    """
    scaler = params["scaler"]
    avg_filter = params["avg_filter"]

    # Set up the SimpleBlobDetector parameters
    params_blob = cv2.SimpleBlobDetector_Params()
    params_blob.filterByArea = True
    params_blob.minArea = params["minArea"]
    params_blob.maxArea = params["maxArea"]
    params_blob.filterByCircularity = True
    params_blob.minCircularity = params["minCircularity"]
    params_blob.minThreshold = params["minThreshold"]

    # Create detector with the parameters
    detector = cv2.SimpleBlobDetector_create(params_blob)

    # Image preprocessing
    image = cv2.resize(image, (0,0), fx=scaler, fy=scaler) 
    kernel = np.ones((avg_filter,avg_filter),np.float32)/(avg_filter**2)
    image = cv2.filter2D(image,-1,kernel)

    # Detect blobs
    keypoints = detector.detect(image)
    if len(keypoints) == 0:
        return []

    center_x = keypoints[0].pt[0]/scaler
    center_y = keypoints[0].pt[1]/scaler
    radius = keypoints[0].size/scaler/2
    blob = [center_x, center_y, radius, 1]
    return blob

schneide_detection_params = {
    "edge_len_max": 150,
    "edge_len_min": 30,
    "angle": 45 * np.pi / 180,
    "angle_tolerance": 5 * np.pi / 180,
}

class Marker:
    """
    Class to store and handle markers.
    """

    def __init__(self, xy, rot, section="0"):
        self.x, self.y = xy
        self.rot = rot
        self.section = section

    def __repr__(self):
        return f"Marker(x={self.x}, y={self.y}, rot={self.rot})"

class MarkerSequence:
    """
    Class to store and handle sequences of markers.
    """

    def __init__(self, marker, marker_idx):
        self.marker = marker[marker_idx] # x, y, radius und evidence of markers in sequence
        self.marker_idx = marker_idx # indices corresponding to the original probe_element list
        self.probe_len = len(marker) # len of whole probe_element list
        self.center_idx = -1 

    def get_center_marker_coordinates(self):
        """ 
        Returns:
            Coordinates of the Marker facing the camera
        """
        return self.marker[self.center_idx,:2]
    
    def get_center_marker_idx(self):
        """ 
        Returns:
            Index of the Probe Element where the marker faces the camera
        """
        return self.marker_idx[self.center_idx]

    def sort(self):
        """
        Sort markers based on their y-coordinates.
        This assumes probes going from left to right rotating around the x axis.
        """
        sorted_idx = self.marker[:, 0].argsort()
        self.marker = self.marker[sorted_idx] 
        self.marker_idx = [self.marker_idx[i] for i in sorted_idx]

        # If its not guaranteed that probes are always oriented as assumed:
        # -> ToDo: sort by position on the line given by 2 points

        # Maybe need to find Longest Increasing Subsequence of indices to remove none markers from the sequence, 
        # which could disturb finding of the center marker
        # also wrong detections could be filtered out by that
        # https://www.geeksforgeeks.org/longest-increasing-subsequence-dp-3/

    def evidence(self):
        """
        Calculate the sum of evidence for the marker sequence.
        
        Returns:
            Sum of evidence.
        """
        if len(self.marker) == 0:
            return -1
        return np.sum(self.marker, axis=0)[3]
    
    def max_evidence(self):
        """
        get the evidence of the marker with the most evidence
        
        Returns:
            max evidence 
        """
        if len(self.marker) == 0:
            return -1
        return np.max(self.marker, axis=0)[3]
    
    def find_center_marker(self, half_image_size):
        """
        Find the center marker in the sequence.
        Marker in sequende:
        0: return -1
        2: best marker evidence
        >2: marker with most displacement
        
        Returns:
            Index of the center marker
        """
        # print all markers in sequence
        for i, marker in enumerate(self.marker):
            print(f"marker {i}: {marker}")
        if len(self.marker) == 0: 
            self.center_idx = -1
            print("no marker found")
            return self.center_idx

        if len(self.marker) <= 2: 
            self.center_idx = self.marker[:,3].argmax()
            print("only 2 markers found", self.center_idx)
            return self.center_idx
        
        # self.center_idx = self.__find_center_by_displacement()
        self.center_idx = self.__find_center_by_centeredness(half_image_size)
        print("center marker", self.get_center_marker_idx())
        return self.center_idx
    
    def __find_center_by_centeredness(self, half_image_size):
        """
        Find the center marker by analyzing the centeredness of the markers.
        This assumes that the probe is rotated around the x axis and that the center marker
        is closest to the center of the image.
        
        Returns:
            Index of the center marker.
        """
        dist_x = np.abs(self.marker[:,0] - half_image_size)
        return dist_x.argmin()

    def __find_center_by_displacement(self):
        """
        Find the center marker by analyzing displacements over multible probe images.
        This assumes that the rotation angle is constant such that the displacements is
        highest when the marker faces the camera and that the rotation is around the x axis
        
        Returns:
            Index of the center marker.
        """
        dist_y = np.diff(self.marker[:,0])

        # due to sorting by y-coordinates marker_idx can be ordered ascending or descending
        # seq going from last to first image needs to be considered
        step_x = np.diff(self.marker_idx) % self.probe_len
        if step_x.sum() > self.probe_len / 2: #descending idx
            step_x = [-x for x in self.marker_idx]
            step_x = np.diff(step_x) % self.probe_len

        # correct for missing markers in the sequence
        dist = dist_y/step_x

        # add distance of left and right marker
        dist = dist[1:] + dist[:-1]

        return dist.argmax() + 1

class KeramikMarkerDetector:
    """
    Class to handle detection of probe markers using outer and inner detection methods.
    Method_outer to find marker candidates in the whole image (eg. find outer circle of marker)
    Method_inner to verify and choose best found candidate (eg. also find inner black circle in marker)
    """

    def __init__(self, 
                 probe_elements: List[ProbeElement],
                 method_outer = partial(hough_circle, params = hough_circle_params), 
                 method_inner = partial(blob_detection, params = blob_detection_params)):
        """
        Args:
            probe_elements: List of ProbeElements
            method_outer: Function for detecting markers in image, default is partial application of hough_circle with pre-defined parameters.
            method_inner: Function to verify/choose best found marker, default is partial application of blob_detection with pre-defined parameters.
            Both detection methods need image as their only parameter and need to return [x, y, radius, evidence]
        """
        self.probe_elements = probe_elements
        self.method_outer = method_outer
        self.method_inner = method_inner
        self.half_image_size = 0.5 * probe_elements[0].image_lon_gray.shape[1] # half image size in x direction

    def detect_keramik(self, crop = None) -> Tuple[MarkerSequence, MarkerSequence]:
        """
        Tries to find two sequences of markers in the ProbeElement images,
        corresponding to the two markers visible in a 360° rotation of the probe.

        To make detection easier or to find markers in whole probes with 4 markers,
        a cropping parameter can be set to focus on subsections of the images.

        Args:
            crop: Optional cropping parameter. Can be "left", "right", or an array-like object of shape (2, 2).

        Returns:
        Tuple[MarkerSequence, MarkerSequence]: The two sequences of markers found.
        Tuple[MarkerSequence, None]: Only one marker found.
        Tuple[None, None]: no markers are found.
        """
        crop, crop_correction = self.__get_crop(self.probe_elements[0].image_lon_gray.shape, crop)

        # find best fitting marker candidate per probe element
        candidates = []
        for element in self.probe_elements:
            candidate = self.find_candidate(element, crop)
            if candidate[0] > -1:
                candidate = candidate + crop_correction
            candidates.append(candidate)
        candidates = np.array(candidates)

        sequence_1 = self.find_sequence(candidates)
        if sequence_1.evidence() <= 2:
            return None, None

        sequence_2 = self.find_sequence(candidates, sequence_1.marker_idx)
        if sequence_2.evidence() <= 2 and sequence_1.max_evidence() >= 2:
            return sequence_1, None
        
        if sequence_1.max_evidence() >= 2 or sequence_2.max_evidence() >= 2:
            return sequence_1, sequence_2
        
        return None, None

    def find_candidate(self, probe_element: ProbeElement, crop):
        """
        Find the best marker candidate in the given probe element.
        
        Args:
            probe_element: Input image of the probe element.
        
        Returns:
            Best marker candidate
        """

        image_croped = probe_element.image_lon_gray[crop[0][0]:crop[0][1],crop[1][0]:crop[1][1]]

        crop_radius = 170
        # crop edges to prevent out of bounce
        crop_edges = image_croped[crop_radius:-crop_radius,crop_radius:-crop_radius]

        # use mehtod_outer to find marker candidates
        candidates = self.method_outer(crop_edges)

        if len(candidates) == 0:
            return[-1,-1,-1,-1]

        for i in range(candidates.shape[0]):
            # crop to found marker and use method_inner 
            crop_candidate = image_croped[int(candidates[i][1]):int(candidates[i][1]+2*crop_radius),int(candidates[i][0]):int(candidates[i][0]+2*crop_radius)]
            inner = self.method_inner(crop_candidate)
            if len(inner) > 0: # refine marker center with mathod_inner result
                candidates[i] = candidates[i] + [0,0,-inner[2],0] + inner
            else: # else correct for previous croped edges
                candidates[i] = candidates[i] + [crop_radius,crop_radius,0,0]

        # return marker with most evidence
        moste_evidence = np.argmax(candidates, axis=0)[3]
        candidate = candidates[moste_evidence]

        # draw found candidates
        if Config.SAVE_INTERMEDIATE:
            tmp = image_croped.copy()
            cv2.circle(tmp, (int(candidate[0]), int(candidate[1])), int(candidate[2]), (255, 0, 0), 2)
            cv2.circle(tmp, (int(candidate[0]), int(candidate[1])), int(candidate[2]), (255, 0, 0), 2)
            cv2.imwrite(Config.output_path + "/" + probe_element.element_name + "_" + str(probe_element.rotation_table_angle) + ".png", tmp)

        return candidate
    
    def find_sequence(self, candidates, exclude = []) -> MarkerSequence:
        """
        Find a sequence of markers which lie on a line and have the most evidence combined. 
        optionally excluding certain indices to eg. finde second marker sequence by excluding first.
        
        Args:
            candidates: Marker candidates for all probe images
            exclude: List of indices to exclude from the search.
        
        Returns:
            MarkerSequence representing the sequence of markers.
        """
        marker_idx = self.__check_marker_alignment(candidates, exclude)
        print("num candidates", marker_idx)    

        marker_sequence = MarkerSequence(candidates, marker_idx)
        marker_sequence.sort()
        marker_sequence.find_center_marker(self.half_image_size)
        return marker_sequence

    def __check_marker_alignment(self, candidates, exclude=[]):
        
        max_distance = 10 # max acceptable pixel distance from marker to line
        points = candidates[:,0:2]

        best_fit_idx = []
        best_evidence = 0

        include = np.where(~(points == [-1, -1]).all(axis=1))[0]
        include = list(set(include) - set(exclude))

        # consider all lines spanned by markers max 3 images apart
        for i, j in itertools.product(include, [1,2,3]):
            
            if not((i+j)%len(points) in include):
                continue

            p1 = points[i]
            p2 = points[(i+j)%len(points)]

            # the line spanned by the two points should be almost horizontal
            angle = np.arctan2(p2[1]-p1[1], p2[0]-p1[0])
            if np.abs(angle) > 0.1 and np.abs(angle) < np.pi-0.1:
                continue

            # only consider points around the two base points to exclude seconde marker 
            window = np.array(range(i-int(len(points)/8), i+j+int(len(points)/8)))% len(points)

            dist = np.abs(np.cross(p2-p1,points-p1)/np.linalg.norm(p2-p1))
            aligned_idx = np.where(dist < max_distance)[0]
            aligned_idx = [p for p in aligned_idx if p in window and p in include]

            # Todo remove close points could filter out some wrong detections



            # keep sequence with most evidence
            aligned = candidates[aligned_idx]
            if np.sum(aligned,axis=0)[3] > best_evidence:
                best_fit_idx = aligned_idx
                best_evidence = np.sum(aligned,axis=0)[3]


        return best_fit_idx
    
    def __detect_outer(self, probe):
        return self.method_outer(probe)

    def __detect_inner(self, probe):
        return self.method_inner(probe)
    
    def __get_crop(self, img_shape, crop):

        if crop == None:
            img_crop = [[0,int(img_shape[0])],[0,int(img_shape[1])]]
        elif crop == "left":
            img_crop = [[0,int(img_shape[0])],[0,int(img_shape[1]/2)]]
        elif crop == "right":
            img_crop = [[0,int(img_shape[0])],[int(img_shape[1]/2),int(img_shape[1])]]
        elif crop == "top":
            img_crop = [[0,int(img_shape[0]/2)],[0,int(img_shape[1])]]
        elif crop == "bottom":
            img_crop = [[int(img_shape[0]/2),int(img_shape[0])],[0,int(img_shape[1])]]
        else:
            img_crop = crop

        return img_crop, np.array([img_crop[1][0] ,img_crop[0][0],0,0])


def detect_markers_half(probe: Probe, crop="bottom", status_callback: StatusCallback = default_status_callback) -> List[Marker]:
    detector = KeramikMarkerDetector(probe.elements)
    marker_1, marker_2 = detector.detect_keramik(crop=crop)
    markers = []
    if marker_1 != None and marker_1.max_evidence() >= 2:
        idx = marker_1.get_center_marker_idx()
        rot = probe.elements[idx].rotation_table_angle
        markers.append(Marker(marker_1.get_center_marker_coordinates(), rot))
    if marker_2 != None and marker_2.max_evidence() >= 2:
        idx = marker_2.get_center_marker_idx()
        rot = probe.elements[idx].rotation_table_angle
        markers.append(Marker(marker_2.get_center_marker_coordinates(), rot))
    if len(markers) != 2:
        status_callback(f"Warning: expected 2 markers in {crop} half but found {len(markers)}")
    return markers

def detect_markers_full(probe: Probe, status_callback: StatusCallback = default_status_callback) -> List[Marker]:
    markers = []
    markers.extend(detect_markers_half(probe, "bottom", status_callback))
    markers.extend(detect_markers_half(probe, "top", status_callback))
    return markers


#######################################
########## Expampe Usecases ###########
#######################################

import os
import re

# load_images from class Probe to get ProbeElements
def load_images(image_loff_path: str, load_incident: bool):
    elements = []

    for filename in os.listdir(image_loff_path):
        # guess rotation table angle from filename
        matches = re.findall(r'[_|\.|-](\d{1,3})d?', filename)
        
        if len(matches) == 0:
            raise Exception("Could not extract rotation table angle / idx from filename: " + filename)
        
        rotation_table_angle_deg = int(matches[-1])
        
        probe_element = ProbeElement(image_loff_path + "/" + filename, load_incident, rotation_table_angle_deg, True)
        elements.append(probe_element)

    elements.sort(key=lambda x: x.rotation_table_angle)
    
    for i, probe_element in enumerate(elements):
        probe_element.rotation_table_angle = (360.0 / len(elements)) * i * np.pi / 180

    return elements


if __name__ == "__main__":

    # Example 1
    # Search Marker on whole images. 

    # probe elements given
    data = "datasets/Test-Scans_Feb2024/5CA675z4/5CA675z4/5CA675z4_Lon"
    probe_elements = load_images(data, True)
    
    detector = KeramikMarkerDetector(probe_elements)
    marker_seq_1, marker_seq_2 = detector.detect_keramik()

    if marker_seq_1 != None:
        marker_seq_1.get_center_marker_idx() # get index of probe_element which contains the marker facing the camera
        print("marker1", marker_seq_1.get_center_marker_coordinates()) # get coordinates of that marker (x, y)
    
    if marker_seq_2 != None:
        marker_seq_2.get_center_marker_idx()
        print("marker2", marker_seq_2.get_center_marker_coordinates())
    

    # Example 2
    # Search Left and Right half of Image seperatly in case both sides have a Marker 

    # probe elements given
    data = "datasets/Test-Scans_Feb2024/5CA675z4/5CA675z4/5CA675z4_Lon"
    probe_elements = load_images(data, True)
    
    detector = KeramikMarkerDetector(probe_elements)
    marker_seq_1, marker_seq_2 = detector.detect_keramik(crop="right")

    if marker_seq_1 != None:
        marker_seq_1.get_center_marker_idx() # get index of probe_element which contains the marker facing the camera
        print("marker1", marker_seq_1.get_center_marker_coordinates()) # get coordinates of that marker (x, y)
        # else exception or warning?
        # diffrent routine to choose marker by hand?

    if marker_seq_2 != None:
        marker_seq_2.get_center_marker_idx()
        print("marker2", marker_seq_2.get_center_marker_coordinates())

    marker_seq_1, marker_seq_2 = detector.detect_keramik(crop="left")

    if marker_seq_1 != None:
        marker_seq_1.get_center_marker_idx()
        print("marker1", marker_seq_1.get_center_marker_coordinates())

    if marker_seq_2 != None:
        marker_seq_2.get_center_marker_idx()
        print("marker2", marker_seq_2.get_center_marker_coordinates())
    
