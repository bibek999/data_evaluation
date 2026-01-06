import Config
import cv2
import numpy as np
from Probe import Probe
from hdf5handler import hdf5
import pickle

# img_type: 'img', 'silhouette', 'mask'
def get_probe_image_by_type(path, img_type: str, idx: int = None, rot: float = None, section: str = None):
    # create instance of hdf5handler
    HD = hdf5.CLASS_hdf5_handler()

    # open file in read-mode
    HD.openFile( path, t_mode = 'r' )

    conditions = [f"image_type=='{img_type}'"]
    if section is not None:
        conditions.append(f"section=='{section}'")
    if rot is not None:
        conditions.append(f"rotation_angle=={rot}")

    images = HD.getDataByType(t_data_type="scan3d_image", condition=conditions)
    if not images.ok:
        raise Exception("No images found in HDF5 file")
    if idx != None:
        idx_mod = idx % len(images.data)
        image_data = images.data[idx_mod]
    else:
        # get first image in hdf5 file
        image_data = images.data[0]
    
    fn_hash = image_data.filename_hash
    # read binary data
    bin = HD.readBinaryData(t_filename_hash= fn_hash)
    HD.closeFile()

    return bin, image_data

def get_probe_image(path, idx: int = None, rot: float = None, section: str = None) :
    bin, image_data = get_probe_image_by_type(path, 'img', idx, rot, section)
    # decode binary data to (png) image
    bin = np.frombuffer(bin.binary_data, dtype=np.uint8)
    im = cv2.imdecode(bin, cv2.IMREAD_GRAYSCALE)    
    return im, image_data


def get_probe_silhouette(path, idx: int = None, rot: float = None, section: str = None):
    bin, image_data = get_probe_image_by_type(path, 'silhouette', idx, rot, section)
    ndarray = pickle.loads(bin.binary_data)
    return ndarray, image_data

def get_image_size(path, section: str = None):
    im, _ = get_probe_image(path, section=section)
    return im.shape[:2]

def get_probe_thumbnail(path, idx: int = None, rot: float = None, section: str = None):
    im, _ = get_probe_image(path, idx, rot, section)
    # resize to thumbnail size
    factor = min(Config.THUMBNAIL_H / im.shape[0], Config.THUMBNAIL_W / im.shape[1])
    return cv2.resize(im, None, fx=factor, fy=factor), im.shape