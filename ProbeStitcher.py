
import cv2
from Probe import Probe
from ProbeElement import ProbeElement
import Config
import numpy as np
import Contour
import math
from ProgressReporter import ProgressReporter, StatusCallback, ProgressCallback, default_status_callback, default_progress_callback

from ProbeRectifier import ProbeRectifier

def stitch_images(im1, im2, dx, dy):
    h, w = im1.shape[:2]
    h2, w2 = im2.shape[:2]
    # stitch the two images together
    new_im = np.zeros((h + h2 - dy, w), dtype=np.uint8)
    # insert first image at the bottom
    new_im[-h:, :] = im1
    # insert second image at the top
    dst_x = max(0, dx)
    src_x = max(0, -dx)
    dst_w = min(w-dst_x, w2-src_x)
    new_im[:h2, dst_x:dst_w+dst_x] = im2[:, src_x:dst_w+src_x]
    return new_im

def stitch_elements(element1: ProbeElement, element2: ProbeElement):
    if not hasattr(element1, 'image_binary') or not hasattr(element2, 'image_binary'):
        raise Exception("Binary image is not set. Call convert_to_binary() first.")
    
    # find first and last white pixel in the last row of the binary image
    row = element2.image_binary[-1, :]
    first_white = np.argmax(row > 0)
    last_white = len(row) - np.argmax(row[::-1] > 0)

    # within the overlap between two layers, crop a section of the specimen's surface to use for pattern matching
    overlap = Config.LAYER_MINIMUM_OVERLAP

    # get the cropped pattern from element2
    pattern = element2.image_lon_gray[-overlap:, first_white:last_white]

    # search pattern in elem1
    TOLERANCE = 25
    h, w = element1.image_lon_gray.shape[:2]
    h2, w2 = element2.image_lon_gray.shape[:2]
    dw = w - w2
    result = cv2.matchTemplate(element1.image_lon_gray[:, first_white+dw//2-TOLERANCE:last_white+dw//2+TOLERANCE], pattern, cv2.TM_CCOEFF_NORMED)

    # get the location of the best match
    _, _, _, max_loc = cv2.minMaxLoc(result)
    dx, dy = max_loc
    # convert to image coordinates
    dx = np.round(dx - TOLERANCE)
    dy = np.round(dy + overlap)
    print(dx, dy)
    dx = dx + dw//2

    element1.image_lon_gray = stitch_images(element1.image_lon_gray, element2.image_lon_gray, dx, dy)
    element1.image_binary = stitch_images(element1.image_binary, element2.image_binary, dx, dy)


    if Config.SAVE_INTERMEDIATE:
        cv2.imwrite(element1.intermediate_path + "stitch_" + element1.element_name + ".png", element1.image_lon_gray)
        cv2.imwrite(element1.intermediate_path + "stitch_" + element1.element_name + "_binary.png", element1.image_binary)


def stitch(layer1: Probe, layer2: Probe, progress_callback: ProgressCallback = default_progress_callback):
    # Check if the two layers have the same number of elements
    if len(layer1.elements) != len(layer2.elements):
        raise ValueError(f"The two layers must have the same number of elements to stitch. Got {len(layer1.elements)} and {len(layer2.elements)}.")
    
    # check if probes are rectified
    if not layer1.is_rectified or not layer2.is_rectified:
        raise ValueError("Both probes must be rectified to stitch.")

    # stitch elements
    for i in ProgressReporter(range(len(layer1.elements)), desc="ProbeStitcher::Stitching Layers", progress_callback=progress_callback):
        print(f"Stitching element {i+1}/{len(layer1.elements)}")
        # get the two elements
        elem1 = layer1.elements[i]
        elem2 = layer2.elements[i]

        # elem1.convert_to_binary()
        # elem2.convert_to_binary()

        # stitch the two elements
        stitch_elements(elem1, elem2)


