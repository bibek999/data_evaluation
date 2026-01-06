import os
import Config
import pathlib
import re
import cv2
import numpy as np
import Contour
import pickle
from Probe import Probe
from ProbeRectifier import ProbeRectifier
from ProbeStitcher import stitch
from KeramikMarkerDetection import Marker, detect_markers_full, detect_markers_half
from MessschneideDetection import detect_messschneide_half, detect_messschneide_full
from ProgressReporter import ProgressReporter, StatusCallback, ProgressCallback, default_status_callback, default_progress_callback
from datetime import datetime
from hdf5handler import hdf5
from ifwAux.Auxiliary import foo
import HDF5Utils

PROBE_DATA_TEMPLATE = {
    "Specimen": "",
    "Specimen_Type": "", # round or flat
    "Specimen_Marker": "", # Keramik, Messschneide, Eindruck, Sonstiges
    "Specimen_Status": "", # unbroken or broken
    "Folder": "",
    "Person": "",
    "Date": "",
    "Test_Duration": "",
    "Layer_Folders": [],
    "Markers": [], # 
    "Data_Error": "",
    "Hdf_Container": "",
}

detection_methods_per_marker_broken = {
    "Keramik": detect_markers_half,
    "Messschneide": detect_messschneide_half,
}

detection_methods_per_marker_unbroken = {
    "Keramik": detect_markers_full,
    "Messschneide": detect_messschneide_full,
}

def find_leaf_dir_gen(root_path: pathlib.Path) -> pathlib.Path:
    # filter subdirectories
    child_dirs = [path for path in root_path.iterdir() if path.is_dir()]
    # if no child_dir, yield & return
    if not child_dirs:
        yield root_path
        return
    # otherwise iter tru subdir
    for path in child_dirs:
        # step in and recursive yield
        yield from find_leaf_dir_gen(path)

def find_hdf5_files(root_path: pathlib.Path) -> list:
    # filter hdf5 files
    hdf5_files = [path for path in root_path.rglob("*.hdf5")]
    return hdf5_files

def dataset_path_to_relative(path):
    return str(path).replace(Config.data_path, '')

def probe_data_from_hdf5(path, probe_data: dict):
    # create instance of hdf5handler
    HD = hdf5.CLASS_hdf5_handler()
    # open file in read-mode
    HD.openFile( path, t_mode = 'r' )

    scan_data = HD.getDataByType('scan3d')
    if not scan_data.ok:
        print("hdf5 file does not contain any scan data")
        return None

    scan_data = scan_data.data[0]

    probe_data["Specimen"] = scan_data.specimen
    probe_data["Specimen_Type"] = scan_data.specimen_type
    probe_data["Specimen_Status"] = scan_data.specimen_status
    probe_data["Specimen_Marker"] = scan_data.specimen_marker
    probe_data["Person"] = scan_data.person
    probe_data["Date"] = scan_data.date
    probe_data["Test_Duration"] = str(scan_data.testduration)
    probe_data["Num_Layers"] = 1
    probe_data["Markers"] = []

    # load markers
    markers = HD.getDataByType(t_data_type="scan3d_marker")
    if markers.ok:
        for marker_data in markers.data:
            marker = Marker((float(marker_data.x), float(marker_data.y)), float(marker_data.rotation_angle), marker_data.section)
            probe_data["Markers"].append(marker.__dict__)

    HD.closeFile()




def get_probe_list(hdf5_only: bool = False, progress_callback: ProgressCallback = default_progress_callback) -> list[dict]:
    probe_data_dict = {}

    print("Parsing dataset folder...")
    probe_folders = list(find_leaf_dir_gen(pathlib.Path(Config.data_path)))
    hdf_probes = find_hdf5_files(pathlib.Path(Config.data_path))

    #print(probe_folders)
    #print(hdf_probes)

    # assume format Probename_Laufzeit_[top/bottom_][layerX_](Lon/Loff)
    # for probe_folder in ProgressReporter(probe_folders, desc="ProbeConverter::Getting Probe List", progress_callback=progress_callback):
    for probe_folder in probe_folders:

        folder_name = probe_folder.parts[-1]
        specimen_name = folder_name.split("_")[0]

        # skip eval folders
        if folder_name.startswith("Eval_top") or folder_name.startswith("Eval_bottom"):
            continue

        # skip leaf dirs that have no tags like Lon, layerX etc as they are expected to be empty / invalid
        if folder_name == specimen_name:
            continue

        # search for first folder in parent folder hierarchy that does not contain layer or Lon/Loff or top/bottom in it's name but does contain the specimen name
        probe_main_folder = None
        for parent in [probe_folder] + list(probe_folder.parents):
            if specimen_name in parent.parts[-1] and not re.search(r"layer\d+|Lon|Loff|top|bottom", parent.parts[-1]):
                probe_main_folder = parent
                break
        if probe_main_folder is None:
            print(f"Warning: Could not identify main folder for {dataset_path_to_relative(probe_folder)}")
            continue
        
        # set specimen name to parent folder name, as it may contain additional information (test duration)
        specimen_name = probe_main_folder.parts[-1]

        # internal_probe_id = re.sub(r"Lon|Loff|layer\d+|top|bottom|_", "", folder_name)
        if specimen_name in probe_data_dict:
            if dataset_path_to_relative(probe_main_folder) != probe_data_dict[specimen_name]['Folder']:
                print(f"Warning: {specimen_name} already found in {probe_data_dict[specimen_name]['Folder']}. Skipping: {dataset_path_to_relative(probe_main_folder)}")
                continue
            if "Lon" in folder_name:
                probe_data_dict[specimen_name]["Num_Layers"] += 1
                probe_data_dict[specimen_name]["Layer_Folders"].append(dataset_path_to_relative(probe_folder))
            continue
        if "Loff" in folder_name:
            continue

        # initialize probe_data 
        probe_data = PROBE_DATA_TEMPLATE.copy()

        # check probe_folder and parent folders for hdf5 file with specimen_name in it
        hdf5_file = ""
        for hdf5 in hdf_probes:
            # check if hdf5 file path is a substring of probe_folder
            if specimen_name in hdf5.parts[-1] and str(probe_folder).startswith(str(hdf5.parent)):
                hdf5_file = str(hdf5)
                probe_data_from_hdf5(hdf5_file, probe_data)
                break
        
        if hdf5_file == "":
            if hdf5_only:
                continue
            is_broken = len( re.findall(r"top|bottom", folder_name) ) > 0
            probe_data["Specimen"] = specimen_name
            probe_data["Specimen_Type"] = ""
            probe_data["Specimen_Status"] = "broken" if is_broken else "unbroken"
            probe_data["Person"] = ""
            probe_data["Date"] = datetime.fromtimestamp(os.path.getmtime(probe_folder)).strftime('%Y-%m-%d %H:%M')
            probe_data["Test_Duration"] = ""
            probe_data["Num_Layers"] = 1
        probe_data["Data_Error"] = ""
        probe_data["Hdf_Container"] = hdf5_file
        probe_data["Layer_Folders"] = [dataset_path_to_relative(probe_folder)]
        probe_data["Folder"] = dataset_path_to_relative(probe_main_folder)
        probe_data_dict[specimen_name] = probe_data

    return list(probe_data_dict.values())


def get_probe_thumbnail(path: str, idx: int = None, rot: float = None, section: str = None) -> np.ndarray:
    path = Config.data_path + path
    # check if path is a valid path
    if not os.path.exists(path):
        return None
    # check if there is a hdf5 file in the path
    hdf5_files = find_hdf5_files(pathlib.Path(path))
    if len(hdf5_files) > 0:
        return HDF5Utils.get_probe_thumbnail(hdf5_files[0], idx, rot, section)
    # get any Lon folder
    probe_folders = list(find_leaf_dir_gen(pathlib.Path(path)))
    for probe_folder in probe_folders:
        if "Lon" in probe_folder.parts[-1]:
            # get first image in folder
            for image in probe_folder.rglob("*.tiff"):
                im = cv2.imread(str(image), cv2.IMREAD_GRAYSCALE)
                factor = min(Config.THUMBNAIL_H / im.shape[0], Config.THUMBNAIL_W / im.shape[1])
                return cv2.resize(im, None, fx=factor, fy=factor), im.shape
    return None

def convert(probe_data: dict, status_callback: StatusCallback = default_status_callback, progress_callback: ProgressCallback = default_progress_callback):
    # in case of unbroken probes, only fill top_probes
    top_layers: dict[int, Probe] = {}
    bottom_layers: dict[int, Probe] = {}

    # load all probes in Layer_Folders
    for i,layer_folder in enumerate(probe_data["Layer_Folders"]):
        layer_path = Config.data_path + layer_folder
        # check if path is a valid path
        if not os.path.exists(layer_path):
            status_callback(f"Path {layer_path} does not exist")
            return
        probe = Probe(probe_data["Specimen"], is_rectified=False)
        image_loff_path = layer_path.replace("Lon", "Loff")
        layer = re.findall(r"layer(\d+)", layer_folder)
        if layer:
            layer = int(layer[0])
        else:
            layer = 0
        probe.load_images(image_loff_path, load_incident=True, status_callback=status_callback, progress_callback=progress_callback)
        probe.gauge_section = probe_data["Gauge_Sections"][i] if "Gauge_Sections" in probe_data else None
        # check if bottom in layer_folder 
        if "bottom" in layer_folder:
            if layer in bottom_layers:
                status_callback(f"Layer identification error in probe folder {layer_folder}")
                return
            bottom_layers[layer] = probe
        else:
            if layer in top_layers:
                status_callback(f"Layer identification error in probe folder {layer_folder}")
            top_layers[layer] = probe
        
        # rectify the probe
        probe_rectifier = ProbeRectifier(probe)
        lower_bound = min(probe.gauge_section)
        upper_bound = max(probe.gauge_section)
        # convert to full size
        factor = probe.image_shape()[0] / Config.THUMBNAIL_W
        lower_bound = int(lower_bound * factor)
        upper_bound = int(upper_bound * factor)
        probe_rectifier.set_parameters(lower_bound, upper_bound)
        probe_rectifier.prepare_for_warping(status_callback, progress_callback)
        if probe_data["Specimen_Type"] == "round":
            probe_rectifier.rectify(status_callback, progress_callback)
        elif probe_data["Specimen_Type"] == "flat":
            # symmetric rectify does not require local axes identification but only rectifies rotation axis
            probe_rectifier.symmetric_rectify(status_callback, progress_callback)
        else:
            status_callback(f"Unknown specimen type {probe_data['Specimen_Type']}")
            return
        
        # remove background and compute silhouette
        for elem in probe.elements:
            elem.even_out_incident_background()
            elem.compute_silhouette(status_callback=status_callback)
    
    # sort probes by layer
    top_layers = dict(sorted(top_layers.items()))
    bottom_layers = dict(sorted(bottom_layers.items()))

    # stitch layers belonging to same half
    def stitch_layers(layers: dict[int, Probe], progress_callback: ProgressCallback = default_progress_callback):
        if len(layers) == 0:
            return
        first_layer_key = min(layers.keys())
        for i, layer in enumerate(layers.values()):
            if i == 0:
                continue
            # stitch with previous layer
            stitch(layers[first_layer_key], layer, progress_callback=progress_callback)
    stitch_layers(top_layers, progress_callback=progress_callback)
    stitch_layers(bottom_layers, progress_callback=progress_callback)

    # 1 or 2 layers, depending on broken or unbroken probe
    probe_layers = []
    probe_layers.append(next(iter(top_layers.values())))
    if len(bottom_layers) > 0:
        probe_layers.append(next(iter(bottom_layers.values())))

    # identify Markers
    markers = []
    if probe_data["Specimen_Status"] == "broken":
        if probe_data["Specimen_Marker"] in detection_methods_per_marker_broken:
            method = detection_methods_per_marker_broken[probe_data["Specimen_Marker"]]
            markers.append(method(probe_layers[0], status_callback=status_callback))
            markers.append(method(probe_layers[1], status_callback=status_callback))
    if probe_data["Specimen_Status"] == "unbroken":
        if probe_data["Specimen_Marker"] in detection_methods_per_marker_unbroken:
            method = detection_methods_per_marker_unbroken[probe_data["Specimen_Marker"]]
            markers.append(method(probe_layers[0], status_callback=status_callback))

    # save Lon images, silhouettes, masks and metadata in HDF5 container
    hdf5_save(probe_layers, probe_data, markers, status_callback=status_callback, progress_callback=progress_callback)


def hdf5_save(probe_layers: list[Probe], probe_data: dict, markers: list[Marker], status_callback: StatusCallback = default_status_callback, progress_callback: ProgressCallback = default_progress_callback):
        
    # create instance of hdf5handler
    HD = hdf5.CLASS_hdf5_handler()

    path = Config.data_path + probe_data["Folder"] + "/" + probe_data["Specimen"] + ".hdf5"

    # open file in write-mode
    HD.openFile( path, t_mode = 'w' ) # create new file
    

    def write_binary_image(t_binary_data: bytes, t_filename: str, image_type: str, section: str, fn: str, rot: float) -> str:
        #
        # writeBinaryData returns the "hashed filename" within hdf5-file
        hash = HD.writeBinaryData(t_binary_data = t_binary_data,
                                    t_filename = t_filename, t_created_by = 'automated' )
        #
        # write table entry for each individual image
        s3d_image = {'specimen' : probe_data["Specimen"], 
                     'section' : section, 
                     'filename' : fn, 
                     'filename_hash' : hash, 
                     'image_type': image_type,      # img, mask, silhouette
                     'rotation_angle' : rot }
        HD.writeDataset(foo(data_type = 'scan3d_image', data = [s3d_image]))

    #
    # process probes:
    for l,probe_layer in enumerate(probe_layers):
        for no, elem in enumerate(ProgressReporter(probe_layer.elements, desc="ProbeConverter::Writing HDF5", progress_callback=progress_callback)):
            
            _, bin  = cv2.imencode(".png", elem.image_lon_gray)
            fn = probe_data["Specimen"] + "_img_" + str(l) + "_" + str(elem.rotation_table_angle) + ".png"
            write_binary_image(t_binary_data = bin.tobytes(),
                                 t_filename = fn,
                                 section = l,
                                 fn = fn,
                                 image_type= 'img',
                                 rot = elem.rotation_table_angle)
            
            _, bin  = cv2.imencode(".png", elem.image_binary)
            fn = probe_data["Specimen"] + "_mask_" + str(l) + "_" + str(elem.rotation_table_angle) + ".png"
            write_binary_image(t_binary_data = bin.tobytes(),
                                 t_filename = fn,
                                 section = l,
                                 fn = fn,
                                 image_type= 'mask',
                                 rot = elem.rotation_table_angle)
            
            bin = pickle.dumps(elem.silhouette)
            fn = probe_data["Specimen"] + "_silhouette_" + str(l) + "_" + str(elem.rotation_table_angle) + ".npy"
            write_binary_image(t_binary_data = bin,
                                 t_filename = fn,
                                 section = l,
                                 fn = fn,
                                 image_type= 'silhouette',
                                 rot = elem.rotation_table_angle)
        
        #
        # write markers
        for marker in markers[l]:
            marker_data = { 'specimen' : probe_data["Specimen"],
                            'section' : l,
                            'x' : marker.x,
                            'y' : marker.y,
                            'rotation_angle' : marker.rot,
                }
            HD.writeDataset(foo(data_type = 'scan3d_marker', data = [marker_data]))
        
        #
        # write scan meta data for each layer
        scan = {'specimen' : probe_data["Specimen"],
                'specimen_status' : probe_data["Specimen_Status"],
                'specimen_type' : probe_data["Specimen_Type"], 
                'specimen_marker' : probe_data["Specimen_Marker"], 
                'section' : l, 
                'person' : probe_data["Person"], 
                'date' : probe_data["Date"], 
                'comment' : 'no comment', 
                'testduration' : probe_data["Test_Duration"],
            }
        HD.writeDataset(foo(data_type = 'scan3d', data = [scan]))
        
    HD.closeFile()

    status_callback(f"Specimen {probe_data['Specimen']} saved in HDF5 container. Size: {os.path.getsize(path) / 1024 / 1024:.2f} MB")


