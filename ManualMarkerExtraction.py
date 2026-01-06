
import cv2
import numpy as np
from ProbeElement import ProbeElement
from Probe import Probe
from ProgressReporter import StatusCallback, default_status_callback
import Config
import HDF5Utils

def generate_circular_marker_image_series(probe_data: dict, status_callback: StatusCallback = default_status_callback):
    marker_region = probe_data["Marker_Region"]
    im, im_data = HDF5Utils.get_probe_image(probe_data["Hdf_Container"], idx=marker_region["idx"])

    crop = im[marker_region["y"]:marker_region["y"] + marker_region["h"], 
              marker_region["x"]:marker_region["x"] + marker_region["w"]]
    
    # calculate the center of the crop
    center_x = marker_region["x"] + marker_region["w"] // 2
    center_y = marker_region["y"] + marker_region["h"] // 2
    
    silhouette, _ = HDF5Utils.get_probe_silhouette(probe_data["Hdf_Container"], idx=marker_region["idx"])
    # print(centery, silhouette[centery])
    radius = (silhouette[center_y][2] - silhouette[center_y][1]) / 2

    im_left, _ = HDF5Utils.get_probe_image(probe_data["Hdf_Container"], idx=marker_region["idx"] - 1)
    im_right, _ = HDF5Utils.get_probe_image(probe_data["Hdf_Container"], idx=marker_region["idx"] + 1)

    # assume 10° offset between images, move crop accordingly
    angle_offset = 10 * np.pi / 180

    # calculate the new center for the left and right images
    crop_left_x = int(center_x - radius * np.sin(angle_offset) - marker_region["w"] // 2)
    crop_right_x = int(center_x + radius * np.sin(angle_offset) - marker_region["w"] // 2)

    crop_left = im_left[marker_region["y"]:marker_region["y"] + marker_region["h"],
                        crop_left_x:crop_left_x + marker_region["w"]]
    crop_right = im_right[marker_region["y"]:marker_region["y"] + marker_region["h"],
                          crop_right_x:crop_right_x + marker_region["w"]]
    
    print(radius, crop_left_x, crop_right_x, center_x, center_y)
    
    # concatenate the crops
    crop = np.concatenate((crop_left, crop, crop_right), axis=1)

    return crop

# For Messschneiden, e
def generate_edge_marker_image_series(probe_data: dict, status_callback: StatusCallback = default_status_callback):
    marker_region = probe_data["Marker_Region"]
    im, _ = HDF5Utils.get_probe_image(probe_data["Hdf_Container"], idx=marker_region["idx"])

    crop = im[marker_region["y"]:marker_region["y"] + marker_region["h"], 
              marker_region["x"]:marker_region["x"] + marker_region["w"]]
    
    return crop

def generate_marker_image(probe_data: dict, status_callback: StatusCallback = default_status_callback):

    if not "Marker_Region" in probe_data:
        raise ValueError("Marker_Region not found in probe data")
    
    im_size = HDF5Utils.get_image_size(probe_data["Hdf_Container"])

    # Marker_Region is given in fractional coordinates, scale them to the image size
    marker_region = probe_data["Marker_Region"]
    marker_region["x"] = int(marker_region["x"] * im_size[1])
    marker_region["y"] = int(marker_region["y"] * im_size[0])
    marker_region["w"] = int(marker_region["w"] * im_size[1])
    marker_region["h"] = int(marker_region["h"] * im_size[0])

    if probe_data["Specimen_Marker"] == "Messschneide":
        return generate_edge_marker_image_series(probe_data, status_callback)
    else:
        return generate_circular_marker_image_series(probe_data, status_callback)
    