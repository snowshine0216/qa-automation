#!/bin/bash

URL=$1
JFROG_USER=$2
JFROG_PWD=$3
# check if URL is empty
if [ -z "$URL" ]; then
    echo "URL is empty"
    exit 1
fi

# check if URL is ended with .war
if [[ $URL != *".war" ]]; then
    echo "URL is not ended with .war"
    exit 1
fi
HOME_DIR="/home/mstr"
source $HOME_DIR/constant.sh

echo "Tomcat folder is: $TOMCAT_FOLDER"

# backup file
# if configOverride.properties.bak not in the folder, backup it
if [ ! -f "$TOMCAT_FOLDER/configOverride.properties.bak" ]; then
    echo "backup $TOMCAT_FOLDER/configOverride.properties.bak"
    cp $TOMCAT_FOLDER/webapps/MicroStrategyLibrary/WEB-INF/classes/config/configOverride.properties $TOMCAT_FOLDER/configOverride.properties.bak
fi 

# if trusted.jks.bak not in the folder, backup it
if [ ! -f "$TOMCAT_FOLDER/trusted.jks.bak" ]; then
    echo "backup $TOMCAT_FOLDER/trusted.jks.bak"
    cp $TOMCAT_FOLDER/webapps/MicroStrategyLibrary/WEB-INF/trusted.jks $TOMCAT_FOLDER/trusted.jks.bak
fi


# update hosts before download
echo "update hosts file"
sh $HOME_DIR/update_hosts.sh

# get library war file
echo "download war file: $URL"
# wget  -O  $TOMCAT_FOLDER/webapps/MicroStrategyLibrary.war "$URL" 
curl -u "${JFROG_USER}":"${JFROG_PWD}" -o   $TOMCAT_FOLDER/webapps/MicroStrategyLibrary.war "$URL"
echo "Download war file completed."

if [ $? -ne 0 ]; then
    echo "Failed to download war file"
    exit 1
fi


echo "sleep 30s"
sleep 30 # wait for unpack library war file


echo "copy back configOverride.properties and trusted.jks"
# copy backup file back
cp $TOMCAT_FOLDER/configOverride.properties.bak $TOMCAT_FOLDER/webapps/MicroStrategyLibrary/WEB-INF/classes/config/configOverride.properties
cp $TOMCAT_FOLDER/trusted.jks.bak $TOMCAT_FOLDER/webapps/MicroStrategyLibrary/WEB-INF/trusted.jks


echo "restart tomcat to deploy library"
# restart tomcat
sh $HOME_DIR/restart_library.sh