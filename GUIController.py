import os
import Rofdep
import GUIServer
import ProbeConverter
import Config
from Probe import Probe
from KeramikMarkerDetection import detect_markers_full, detect_markers_half
import threading
import gc
from ProgressReporter import StatusCallback, ProgressCallback
from typing import Dict
import traceback

# per session probes
probe_dict: Dict[str, Probe] = {}
# per session message callbacks
info_cbs = {}
progress_cbs = {}

# STATE_PROBES_LOADED = 1
# STATE_ALIGNED = 5
# STATE_SLICED = 6
# STATE_POINTCLOUD = 7
# STATE_DONE = 42

def init_session(session_id: str):
    info_cbs[session_id] = lambda msg: GUIServer.send_ws_message(session_id, { "info": { "text": msg } })
    progress_cbs[session_id] = lambda text, value, max: GUIServer.send_ws_message(session_id, { "progress": { "text": text, "value": value, "max": max } })

def is_session_initialized(session_id: str):
    return session_id in info_cbs and session_id in progress_cbs

def cleanup_session(session_id: str):
    info_cbs.pop(session_id, None)
    progress_cbs.pop(session_id, None)
    probe_dict.pop(session_id, None)
    gc.collect()

def send_state(session_id: str, state: int):
    GUIServer.send_ws_message(session_id, { "state": state })

def convert_handler(session_id: str, probe_data: dict):
    def do_convert():
        try:
            ProbeConverter.convert(
                probe_data, 
                status_callback=info_cbs[session_id], 
                progress_callback=progress_cbs[session_id]
            )
        except Exception as e:
            tb = traceback.format_exc()
            info_cbs[session_id]("Error during analysis: " + str(e) + "\n" + tb)
    threading.Thread(target=do_convert, daemon=True).start()

def marker_handler(session_id: str, probe_data: dict):
    def do_marker_analysis():
        try:
            tempProbe = Probe("temp", True)
            tempProbe.load_images_hdf5(
                probe_data["Hdf_Container"], 
                status_callback=info_cbs[session_id], 
                progress_callback=progress_cbs[session_id]
            )

            print(detect_markers_full(
                tempProbe,
                status_callback=info_cbs[session_id]
            ))
        except Exception as e:
            tb = traceback.format_exc()
            info_cbs[session_id]("Error during analysis: " + str(e) + "\n" + tb)
    threading.Thread(target=do_marker_analysis, daemon=True).start()

# def load_probes(session_id: str, type: str, job: str, dataset: str, dataset_other: str | None = None):
#     dataset_path_Loff = Config.data_path + dataset
#     # TODO: load other dataset for double_broken
#     def load_probe():
#         try:
#             probe_dict[session_id] = Rofdep.load_probe(
#                 dataset_path_Loff, 
#                 is_shiny=False, 
#                 is_rectified=False, 
#                 load_incident=True,
#                 status_callback=info_cbs[session_id],
#                 progress_callback=progress_cbs[session_id]
#             )
#             send_state(session_id, STATE_PROBES_LOADED)
#         except Exception as e:
#             info_cbs[session_id]("Error loading probe: " + str(e))
#     threading.Thread(target=load_probe, daemon=True).start()

# def get_threshold_image(session_id: str, threshold: int):
#     try:
#         return probe_dict[session_id].threshold_thumbnail(threshold)
#     except Exception as e:
#         info_cbs[session_id]("Error getting threshold image: " + str(e))
#         return None
    
# def analysis(session_id: str, analysis_type: str, job: str, thresh: int, lower_bound: int, upper_bound: int):
#     if not probe_dict[session_id]:
#         info_cbs[session_id]("No probe loaded")
#         return
#     align = not probe_dict[session_id].is_rectified
#     slices = job == "slices"
#     pointcloud = job == "pointcloud"
#     # todo
#     register = job == "register"
#     # todo
#     marker = False

#     # boundaries were selected on a thumbnail, convert to full size
#     factor = probe_dict[session_id].image_shape()[1] / Config.thumbnail_size
#     lower_bound = int(lower_bound * factor)
#     upper_bound = int(upper_bound * factor)
#     print(lower_bound, upper_bound)

#     def do_single_analysis():
#         try:
#             state = Rofdep.single_analysis(
#                 probe_dict[session_id], 
#                 thresh, lower_bound, upper_bound,
#                 align, slices, pointcloud, marker, 
#                 status_callback=info_cbs[session_id], 
#                 progress_callback=progress_cbs[session_id])
#             send_state(session_id, state)
#         except Exception as e:
#             info_cbs[session_id]("Error during analysis: " + str(e))

#     if analysis_type == "single-broken":
#         threading.Thread(target=do_single_analysis, daemon=True).start()
#     elif analysis_type == "single-full":
#         threading.Thread(target=do_single_analysis, daemon=True).start()
#     else: #if analysis_type == "double-broken":
#         info_cbs[session_id]("not implemented")
    
# def save_aligned(session_id: str):
#     if not probe_dict[session_id]:
#         info_cbs[session_id]("No probe loaded")
#         return
#     def do_save():
#         probe_dict[session_id].save_images(Config.output_path + probe_dict[session_id].name, info_cbs[session_id], progress_cbs[session_id])
#         info_cbs[session_id]("Saved aligned images")
#     threading.Thread(target=do_save, daemon=True).start()

def start():
    GUIServer.start()


