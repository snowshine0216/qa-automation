#!/bin/bash

HOME_DIR="/home/mstr"
# script_path="$HOME_DIR/k8s-on-vra-helpers/production/silent_install/scripts"
source $HOME_DIR/constant.sh
# TOMCAT_FOLDER="/opt/apache/tomcat/apache-tomcat-10.1.24"
TOMCAT_BIN_FOLDER="$TOMCAT_FOLDER/bin"

# kill tomcat
echo "kill tomcat"
$TOMCAT_BIN_FOLDER/shutdown.sh

# wait for tomcat to stop
echo "wait for tomcat to stop"
for i in {1..60}
do
    status=$(ps -ef | grep tomcat | grep -v grep)
    if [ -z "$status" ]; then
        echo "tomcat stopped"
        break
    fi
    echo "tomcat is still running, retry $i times"
    sleep 10
done

if [ -n "$status" ]; then
    echo "Failed to stop tomcat, aborting."
    # force kill tomcat if time out
    pkill -f tomcat
fi

# start tomcat
echo "start tomcat"
$TOMCAT_BIN_FOLDER/startup.sh