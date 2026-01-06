from ProbeElement import ProbeElement
import re
import os
import numpy as np
import cv2
from ProgressReporter import ProgressReporter, StatusCallback, ProgressCallback, default_status_callback, default_progress_callback
import Config
from hdf5handler import hdf5
from ifwAux.Auxiliary import foo

class Probe:
    def __init__(self, name: str, is_rectified: bool):
        self.name = name
        self.is_rectified = is_rectified
        self.elements: list[ProbeElement] = []
        self.thumbnail = None


    # deprecated - probe's images should be loaded from hdf5
    def load_images(self, image_loff_path: str, load_incident: bool, status_callback: StatusCallback = default_status_callback, progress_callback: ProgressCallback = default_progress_callback):
        for filename in ProgressReporter(os.listdir(image_loff_path), desc="Probe::Loading images", progress_callback=progress_callback):
            # guess rotation table angle from filename
            matches = re.findall(r'[_|\.|-](\d{1,3})d?', filename)
            
            if len(matches) == 0:
                raise Exception("Could not extract rotation table angle / idx from filename: " + filename)
            
            rotation_table_angle_deg = int(matches[-1])
            
            probe_element = ProbeElement(image_loff_path + "/" + filename, load_incident, rotation_table_angle_deg, self.is_rectified)
            self.elements.append(probe_element)

        self.elements.sort(key=lambda x: x.rotation_table_angle)
        
        for i, probe_element in enumerate(self.elements):
            probe_element.rotation_table_angle = (360.0 / len(self.elements)) * i * np.pi / 180


    def load_images_hdf5(self, hdf5_path: str, status_callback: StatusCallback = default_status_callback, progress_callback: ProgressCallback = default_progress_callback):
        HD = hdf5.CLASS_hdf5_handler()
        HD.openFile( hdf5_path, t_mode = 'r' )        

        images = HD.getDataByType(t_data_type="scan3d_image", condition=["section=='0'"])
        if not images.ok:
            raise Exception("No images found in HDF5 file")
        for i, image in enumerate(ProgressReporter(images.data, desc="Probe::Loading images", progress_callback=progress_callback)):
            fn_hash = image.filename_hash
            # read binary data
            bin = HD.readBinaryData(t_filename_hash= fn_hash)
            # decode binary data to (png) image
            bin = np.frombuffer(bin.binary_data, dtype=np.uint8)
            im = cv2.imdecode(bin, cv2.IMREAD_GRAYSCALE)
            rot_angle = image.rotation_angle
            # create probe element
            elem = ProbeElement("", load_incident=True, rotation_table_angle=rot_angle, is_rectified=self.is_rectified)
            elem.image_lon_gray = im
            elem.image_gray = im
            elem.rotation_table_angle = rot_angle
            elem.element_name = image.specimen
            elem.fn_hash = fn_hash
            self.elements.append(elem)
        self.elements.sort(key=lambda x: x.rotation_table_angle)

        HD.closeFile()


    def save_images(self, output_path: str, status_callback: StatusCallback, progress_callback: ProgressCallback):
        os.makedirs(output_path + "/Loff", exist_ok=True)
        os.makedirs(output_path + "/Lon", exist_ok=True)
        for e in ProgressReporter(self.elements, desc="ProbeRectifier::Saving", progress_callback=progress_callback):
            cv2.imwrite(output_path + "/Loff/" + e.element_name + ".png", e.image_gray)
            cv2.imwrite(output_path + "/Lon/" + e.element_name.replace("Loff", "Lon") + ".png", e.image_lon_gray)

    def threshold_thumbnail(self, threshold: int):
        if self.thumbnail is None:
            factor = Config.THUMBNAIL_W / self.elements[0].image_gray.shape[1]
            self.thumbnail = cv2.resize(self.elements[0].image_gray, None, fx=factor, fy=factor)
        return cv2.threshold(self.thumbnail, int(threshold), 255, cv2.THRESH_BINARY)[1]
    
    def image_Loff_thumbnail(self, idx: int):
        factor = Config.THUMBNAIL_W / self.elements[0].image_gray.shape[1]
        return cv2.resize(self.elements[idx].image_gray, None, fx=factor, fy=factor)
    
    def image_Lon_thumbnail(self, idx: int):
        factor = Config.THUMBNAIL_W / self.elements[0].image_lon_gray.shape[1]
        return cv2.resize(self.elements[idx].image_lon_gray, None, fx=factor, fy=factor)
    
    def image_slice_thumbnail(self, idx: int):
        factor = Config.THUMBNAIL_W / self.elements[0].contour_image.shape[1]
        return cv2.resize(self.elements[idx].contour_image, None, fx=factor, fy=factor)

    def image_shape(self):
        return self.elements[0].image_gray.shape
