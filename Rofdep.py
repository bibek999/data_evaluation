
from Probe import Probe
from ProbeRectifier import ProbeRectifier
import ProbeConverter
import argparse
import Config
import os
import GUIController
from ProgressReporter import StatusCallback, ProgressCallback
import Tests
import signal

# def load_probe(dataset_path_Loff: str, is_rectified, load_incident, status_callback: StatusCallback, progress_callback: ProgressCallback):
#     specimen_name = os.path.basename(dataset_path_Loff).split("_")[0]
#     probe = Probe(specimen_name, is_rectified=False)
#     probe.load_images(dataset_path_Loff, load_incident=True, status_callback=status_callback, progress_callback=progress_callback)
#     return probe

# def single_analysis(
#         probe: Probe, 
#         thresh: int,
#         lower_bound: int,
#         upper_bound: int,
#         align: bool, 
#         slices: bool, 
#         pointcloud: bool, 
#         marker: bool,
#         status_callback: StatusCallback, 
#         progress_callback: ProgressCallback
#         ):
#     os.makedirs(Config.output_path + probe.name, exist_ok=True)
#     state = None
#     if align:
#         probe_rectifier = ProbeRectifier(probe)
#         probe_rectifier.set_parameters(thresh, lower_bound, upper_bound)
#         probe_rectifier.prepare_for_warping(status_callback, progress_callback)
#         probe_rectifier.rectify(status_callback, progress_callback)
#         #probe_rectifier.save_processed_images(Config.output_path + probe.name, status_callback, progress_callback)
#         state = GUIController.STATE_ALIGNED
#     if slices:
#         probe_carver = ProbeCarver(probe)
#         probe_carver.set_parameters(thresh)
#         probe_carver.slices(Config.output_path + probe.name, status_callback, progress_callback)
#         state = GUIController.STATE_SLICED
#     if pointcloud:
#         probe_carver = ProbeCarver(probe)
#         probe_carver.set_parameters(thresh)
#         probe_carver.create_point_cloud(Config.output_path + probe.name, status_callback, progress_callback)
#         state = GUIController.STATE_POINTCLOUD
#     # todo marker detection
#     return state


# def double_broken(path_top: str, path_bot: str, slices: bool, pointcloud: bool, register: bool):
#     pass

def signal_handler(sig, frame):
    if sig == signal.SIGINT:
        print('You pressed Ctrl+C!')
        os.kill(os.getpid(), signal.SIGKILL)

if __name__ == "__main__":
    
    signal.signal(signal.SIGINT, signal_handler)

    # Parse command line arguments
    parser = argparse.ArgumentParser(prog="rofdep-py", description='Steel specimen analysis')
    parser.add_argument('data_folder', type=str, help='Path to datasets folder')
    parser.add_argument('output_folder', type=str, help='Path to results folder')
    parser.add_argument('--test_aligned', type=str, help='Path to LON images')
    parser.add_argument('--test_axis', type=str, help='Path to Loff')
    args = parser.parse_args()

    Config.data_path = str(os.path.realpath(args.data_folder)) + "/"
    Config.output_path = str(os.path.realpath(args.output_folder)) + "/"

    # ProbeConverter.get_probe_list()

    if args.test_aligned:
        Tests.max_countour_test(args.test_aligned)
        exit(0)
        
    if args.test_axis:
        Tests.midaxis(args.test_axis)
        exit(0)


    GUIController.start()

    


