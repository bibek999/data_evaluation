
import os
import glob
import pathlib
import threading
from flask import Flask, render_template, Response, request, send_from_directory
from urllib.parse import parse_qs, urlparse
import websockets
import asyncio
import json 
import GUIController
import shutil
import Config
from cv2 import imencode
from ProbeConverter import get_probe_list, get_probe_thumbnail
from ManualMarkerExtraction import generate_marker_image

app = Flask(__name__, static_url_path='/', static_folder='static')
active_sockets = {}

################
# Flask server #
################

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

@app.route('/')
def index():
    datasets = list(find_leaf_dir_gen(pathlib.Path(Config.data_path)))
    # only show Loff datasets. need Lon for Marker detection & Registering
    datasets = [str(d) for d in datasets if "Loff" in d.parts[-1]]
    datasets = sorted(datasets)
    # remove data_path prefix
    datasets = [d.replace(Config.data_path, '') for d in datasets]
    return render_template('index.jinja', datasets=datasets)

@app.route('/scan')
def page_scan():
    return render_template('scan.jinja', active_page="scan")

@app.route('/marker')
def page_marker():
    probe_list = get_probe_list(hdf5_only=True)
    return render_template('marker.jinja', active_page="marker", probe_list=probe_list)

@app.route('/marker/analysis', methods=['POST'])
def page_marker_analysis():
    session_id = request.cookies.get('session_id')
    if not GUIController.is_session_initialized(session_id):
        return ("Session not initialized", 500)
    GUIController.marker_handler(session_id, request.json)
    return ("Analysing probe", 200)

@app.route('/marker/region', methods=['POST'])
def page_marker_region():
    im = generate_marker_image(request.json)
    _, jpg = imencode('.jpg', im)
    return Response(jpg.tobytes(), mimetype='image/jpeg')


@app.route('/reassemble')
def page_reassemble():
    return render_template('reassemble.jinja', active_page="reassemble")

@app.route('/mesh')
def page_mesh():
    return render_template('mesh.jinja', active_page="mesh")

@app.route('/convert')
def page_convert():
    probe_list = get_probe_list()
    return render_template('convert.jinja', active_page="convert", probe_list=probe_list)

@app.route('/convert/probe', methods=['POST'])
def page_convert_probe():
    session_id = request.cookies.get('session_id')
    if not GUIController.is_session_initialized(session_id):
        return ("Session not initialized", 500)
    GUIController.convert_handler(session_id, request.json)
    return ("Converting probe", 200)

@app.route('/thumbnail/<path:path>')
def page_thumbnail(path):
    idx = request.args.get('idx', default=None, type=int)
    rot = request.args.get('rot', default=None, type=float)
    section = request.args.get('section', default=None, type=int)
    im, orig_res = get_probe_thumbnail(path, idx, rot, section)
    if im is None:
        return ("Error getting thumbnail image", 404)
    headers = {
        'X-Original-Width': str(orig_res[1]),
        'X-Original-Height': str(orig_res[0]),
        'X-Thumbnail-Width': str(im.shape[1]),
        'X-Thumbnail-Height': str(im.shape[0]),
    }
    _, jpg = imencode('.jpg', im)
    return Response(jpg.tobytes(), mimetype='image/jpeg', headers=headers)



####################
# Websocket server #
####################

async def handle_websocket(websocket, path):
    parsed_url = urlparse(path)
    query_params = parse_qs(parsed_url.query)
    session_id = query_params.get('session_id', [None])[0]
    active_sockets[session_id] = websocket
    if session_id is None:
        await active_sockets[session_id].send("ERROR: No session_id provided")
        await websocket.close()
        active_sockets.pop(session_id)
        return
    GUIController.init_session(session_id)
    while True:
        try:
            message = await websocket.recv()
            print(f"< {message}")
        except websockets.exceptions.ConnectionClosed:
            print(f"Connection closed for {session_id}")
            GUIController.cleanup_session(session_id)
            del active_sockets[session_id]
            break

def send_ws_message(session_id, message):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(active_sockets[session_id].send(json.dumps(message)))
    loop.close()

def run_websocket_server(host, port):
    asyncio.set_event_loop(asyncio.new_event_loop())
    loop = asyncio.get_event_loop()
    start_server = websockets.serve(handle_websocket, host, port)
    server = loop.run_until_complete(start_server)
    loop.run_forever()

###########################################################################

def start():
    threading.Thread(target=run_websocket_server, args=('0.0.0.0', 5001), daemon=True).start()
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)
    