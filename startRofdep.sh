#! /bin/bash
# 
# start rofdep


# DATA_PATH=/data/temp/d74_3dscans
# DATA_PATH=/data/temp/p91_3d_scans
DATA_PATH=/data/temp/transfer_scans
# DEST_PATH=/data/temp/kann_gleich_weg/scan3d
DEST_PATH=/data/temp/transfer_scans_ROFDEP

source /data/rofdep_venv/bin/activate; /data/rofdep_venv/bin/python Rofdep.py $DATA_PATH $DEST_PATH; deactivate
