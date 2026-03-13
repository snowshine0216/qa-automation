#!/bin/bash

URL=$1
JFROG_USER=$2
JFROG_PWD=$3

if [ -z "$URL" ]; then
    echo "URL is empty"
    exit 1
fi

# check if URL is ended with .war
if [[ $URL != *".zip" ]]; then
    echo "URL is not ended with .zip"
    exit 1
fi

HOME_DIR="/home/mstr"
# script_path="$HOME_DIR/k8s-on-vra-helpers/production/silent_install/scripts"
source $HOME_DIR/constant.sh

echo "Collaboration Folder is: $COLLAB_FOLDER"

FILENAME=$(basename "$URL")


echo "stop collaboration server"
cd $COLLAB_FOLDER
./collaborationServer.sh stop

sleep 5

# update hosts before download
echo "update hosts file"
sh $HOME_DIR/update_hosts.sh

echo "download $URL"
# wget "$URL" -O $FILENAME
curl -u "${JFROG_USER}":"${JFROG_PWD}" -o $FILENAME "$URL"
echo "Download zip file completed."

if [ $? -ne 0 ]; then
    echo "Failed to download $URL"
    exit 1
fi



echo "remove node_modules folder"
rm -rf node_modules

echo "unzip $FILENAME"
unzip -o $FILENAME

echo "zip node_modules"
zip -r MSTRCollabSvcModule.zip node_modules


# cd $COLLAB_FOLDER/node_modules/mstr-collab-svc
echo "Download prompt-templates.zip"
TEMPLATELINK=$(echo $URL | sed 's/collabservice-linux/prompt-templates/g')
echo "Downloading $TEMPLATELINK"
# update hosts before download
sh $HOME_DIR/update_hosts.sh
curl -u "${JFROG_USER}":"${JFROG_PWD}" -o promptTemplates.zip "$TEMPLATELINK"
if [ $? -ne 0 ]; then
    echo "Failed to download prompt-templates.zip"
    exit 1
fi
# echo "remove prompt-templates folder"
# rm -rf prompt-templates
echo "unzip promptTemplates.zip"
unzip -o promptTemplates.zip -d promptTemplates


# cd $COLLAB_FOLDER
echo "start collaboration server"
./collaborationServer.sh start