import os
import cv2
import numpy as np
from Contour import compute_and_draw, ContourType
from Probe import Probe
from ProgressReporter import default_progress_callback

def max_countour_test(slices_folder):
    probe = Probe("test", False, is_rectified=True)
    probe.load_images(slices_folder, load_incident=False)

    sum_contour = np.full(probe.elements[0].image_gray.shape, 0, dtype=np.float32)

    nrows = probe.elements[0].image_gray.shape[0]
    ncols = probe.elements[0].image_gray.shape[1]

    for i,elem in enumerate(probe.elements):
        _, contour_im, rect = compute_and_draw(~elem.image_gray, ContourType.Line)
        sum_contour += contour_im / 255 / 5
    
        # find first / left object boundary in row
        left_pt = contour_im[nrows-int(nrows/4), :].argmax()

        # find last / right object boundary in row
        right_pt = ncols - contour_im[nrows-int(nrows/4), ::-1].argmax()

        print(i, "maxy:", rect[1], "contour_left:", left_pt, "contour_right:", right_pt, "width:", right_pt - left_pt)
    cv2.imwrite('test.png', sum_contour * 255)
    cv2.imshow('contour', sum_contour)
    cv2.waitKey(0)

def midaxis(specimen_folder):
    probe = Probe("test", False, is_rectified=False)
    probe.load_images(specimen_folder, load_incident=False)

    for elem in probe.elements:
        elem.convert_to_binary(20)
        elem.compute_mid_points_and_axis_iterative(1500, 4000)
