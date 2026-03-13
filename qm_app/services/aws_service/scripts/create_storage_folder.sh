#!/bin/bash
# STORAGE_FOLDER="/home/mstr/storage"
HOME_DIR="/home/mstr"
source $HOME_DIR/constant.sh

echo "Storage Folder is: $STORAGE_FOLDER"

if [ -d "$STORAGE_FOLDER" ]; then
    echo "$STORAGE_FOLDER already exists, exiting."
else
    echo "create $STORAGE_FOLDER"
    mkdir -p $STORAGE_FOLDER
fi