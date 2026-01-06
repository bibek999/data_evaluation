import cv2
import numpy as np
from enum import Enum

class ContourType(Enum):
    Line = 0
    Filled = 1

def compute(image):
    # Determine contour
    idx = 0
    area = -1
    contours, _ = cv2.findContours(image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)

    for i, contour in enumerate(contours):
        contour_area = cv2.contourArea(contour)
        if contour_area > area:
            idx = i
            area = contour_area

    return contours[idx]

def compute_and_draw(image, contour_type: ContourType):
    contour = compute(image)

    rect = cv2.boundingRect(contour)

    # Draw contour image
    contour_img = np.full((image.shape[0], image.shape[1]), 0, dtype=np.uint8)

    if contour_type == ContourType.Line:
        cv2.drawContours(contour_img, [contour], 0, 255, thickness=1)
    elif contour_type == ContourType.Filled:
        cv2.drawContours(contour_img, [contour], 0, 255, thickness=-1)

    return contour, contour_img, rect