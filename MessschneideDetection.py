from typing import List
import cv2
import numpy as np
from Probe import Probe
from ProgressReporter import ProgressReporter, StatusCallback, ProgressCallback, default_status_callback, default_progress_callback
from itertools import chain
from KeramikMarkerDetection import Marker

def __detect_messschneide_l(contour_im):
    """
    Detects vertical offset of the messschneide in the given contour image.
    Messschneide is expected to be of triangular shape with 45° edges and pointing to the left.
    """
    # triangle pattern
    triangle = np.array([
        [0, 0, 0, 0, 0],
        [0, 0, 0, 0, 1],
        [0, 0, 0, 1, 1],
        [0, 0, 1, 1, 1],
        [0, 1, 1, 1, 1],
        [0, 1, 1, 1, 1],
        [0, 1, 1, 1, 1],
        [0, 0, 1, 1, 1],
        [0, 0, 0, 1, 1],
        [0, 0, 0, 0, 1],
        [0, 0, 0, 0, 0],
    ], dtype=np.uint8)
    
    # scale down contour im 
    scale = 1/16
    im = cv2.resize(contour_im, (0, 0), fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
    # pad image with black border in case messschneide is too close to edge
    padding = 32
    im = cv2.copyMakeBorder(im, padding, padding, 0, 0, cv2.BORDER_CONSTANT, value=0)

    # find pattern and highest correlation point
    max_val = 0
    # find messschneide pattern in the image
    for i in range(3):
        pattern = cv2.matchTemplate(im, triangle, cv2.TM_CCOEFF_NORMED)
        _, p_max_val, _, p_max_loc = cv2.minMaxLoc(pattern)
        print("p_max_val", p_max_val, p_max_loc)
        if p_max_val > max_val:
            max_val = p_max_val
            max_loc = p_max_loc
        # remove middle row from pattern to match thinner messschneide 
        triangle = np.delete(triangle, triangle.shape[0]//2, axis=0)
    
    print("maxVal", max_val)

    if max_val < 0.9:
        print("Messschneide pattern not found")
        return None

    # correct for padding and scaling
    max_loc = np.array([max_loc[0], max_loc[1] - padding]) / scale

    # define bounding box around pattern and give it some padding
    bb = np.array([
        max_loc[0] - 16,
        max_loc[1],
        max_loc[0] + triangle.shape[1] / scale,
        max_loc[1] + triangle.shape[0] / scale
    ], dtype=np.int32)

    # get contour
    contour = cv2.findContours(contour_im, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0][0]

    # find contour section inside bounding box
    idx_first = 0
    idx_last = 0
    # idx_tip = 0
    for i in range(len(contour)):
        if bb[0] <= contour[i][0][0] <= bb[2] and bb[1] <= contour[i][0][1] <= bb[3]:
            idx_first = i
            # loop until we find the first point outside the bounding box
            for j in range(i+1, len(contour)):
                if bb[0] <= contour[j][0][0] <= bb[2] and bb[1] <= contour[j][0][1] <= bb[3]:
                    idx_last = j
                else:
                    break
            break

    idx_tip = np.argmin(contour[idx_first:idx_last, 0, 0]) + idx_first

    # clip contour segment such that it starts and ends with the same x value
    start_x = contour[idx_first, 0, 0]
    end_x = contour[idx_last, 0, 0]
    if start_x < end_x:
        idx_last = np.argwhere(contour[idx_first:idx_last, 0, 0] == start_x)[-1][0] + idx_first
    else:
        idx_first = np.argwhere(contour[idx_first:idx_last, 0, 0] == end_x)[0][0] + idx_first
    
    # per x coordinate, collect the min and max y coordinate (upper and lower meshhschneide edges)
    y_coords = []
    last_x = -1
    for idx in chain(range(idx_first, idx_tip), range(idx_last, idx_tip, -1)):
        x = contour[idx, 0, 0]
        if x != last_x:
            y_coords.append(contour[idx, 0, 1])
            last_x = x

    return np.mean(y_coords)

def __detect_messschneide_lr(contour_im):
    """
    Extracts vertical offsets of left and right messschneide corners and returns the mean.
    """
    h,w = contour_im.shape
    left_crop = contour_im[0:h, 0:int(w/2)]
    right_crop = contour_im[0:h, int(w/2):w]
    # flip right crop
    right_crop = cv2.flip(right_crop, 1)
    # detect pattern in each crop
    left = __detect_messschneide_l(left_crop)
    right = __detect_messschneide_l(right_crop)
    if left is None or right is None:
        return None
    if np.abs(left - right) > 5:
        print("Warning: Messschneide candidates detected but probably not valid")
    return (left + right) / 2

def detect_messschneide_half(probe: Probe, crop="bottom", status_callback: StatusCallback = default_status_callback) -> List[Marker]:
    """
    Detects vertical messschneide offset in given half of the probe for two elements (0° and 90°).
    """

    if not hasattr(probe.elements[0], 'image_binary'):
        raise Exception("Binary image is not set. Call convert_to_binary() first.")
    
    markers = []
    for i in [0, round(len(probe.elements)/4)-1]:
        elem = probe.elements[i]
        contour_im = elem.image_binary
        h, w = contour_im.shape
        if crop == "top":
            contour_im = contour_im[0:int(h/2), :]
        elif crop == "bottom":
            contour_im = contour_im[int(h/2):h, :]
        else:
            raise ValueError("Invalid crop value. Use 'top' or 'bottom'.")
        # detect pattern
        offset = __detect_messschneide_lr(contour_im)
        if offset is None:
            continue
        # correct for cropping
        if crop == "bottom":
            offset += int(h/2)
        marker = Marker((elem.image_lon_gray.shape[1] / 2, offset), elem.rotation_table_angle)
        markers.append(marker)
    
    return markers


def detect_messschneide_full(probe: Probe, status_callback: StatusCallback = default_status_callback) -> List[Marker]:
    markers = []
    markers.extend(detect_messschneide_half(probe, "bottom", status_callback))
    markers.extend(detect_messschneide_half(probe, "top", status_callback))
    return markers