#!/bin/bash
system=$1
if [ -z "$system" ]; then
    system='Amazon Linux'
fi

if [[ "$system" == *"REHL 8"* || "$system" == *"REHL 9"* || "$system" == *"Amazon Linux"* ]]; then
    BACKUP_URL="https://s3.amazonaws.com/mstrbak/internal/mstrbak_newos.zip"
else
    BACKUP_URL="https://s3.amazonaws.com/mstrbak/internal/mstrbak.zip"
fi
echo "The backup URL is: $BACKUP_URL"

HOME_DIR="/home/mstr"
BACKUP_FOLDER="/home/mstr/mstrbak"


if [ ! -d "$BACKUP_FOLDER" ]; then
    echo "$BACKUP_FOLDER does not exist"
    mkdir -p $BACKUP_FOLDER
fi

cd $BACKUP_FOLDER
# copy response.json from home dir to backup folder
echo "copy response.json from home dir to backup folder"
cp $HOME_DIR/response.json $BACKUP_FOLDER/response.json
if [ $? -ne 0 ]; then
    echo "Failed to copy response.json"
    exit 1
fi

echo "download mstrbak.zip"
wget $BACKUP_URL -O mstrbak.zip
if [ $? -ne 0 ]; then
    echo "Failed to download mstrbak.zip"
    exit 1
fi

echo "unzip mstrbak.zip"
unzip -o mstrbak.zip 
if [ $? -ne 0 ]; then
    echo "Failed to unzip mstrbak.zip"
    exit 1
fi

echo "change permission for mstrbak"
cd $HOME_DIR/mstrbak/Mstrbak-client
chmod +x fix-permissions.sh

echo "start backup"
./mstrbak -r $BACKUP_FOLDER/response.json > mstrbak.log 2>&1

echo "finish backup"


