#!/bin/bash

HOME_DIR="/home/mstr"
source $HOME_DIR/constant.sh

echo "MSTR BIN FOLDER is: $MSTR_BIN_FOLDER"


# 1. stop iserver by running command /opt/mstr/MicroStrategy/bin/mstrctl -s IntelligenceServer stop
echo "stop iserver"
$MSTR_BIN_FOLDER/mstrctl -s IntelligenceServer stop

# 2. query iserver status by running command /opt/mstr/MicroStrategy/bin/mstrctl -s IntelligenceServer gs | grep -oP '(?<=<state can_be_paused="0">).*?(?=</state>)'
# if it's not stopped, wait for 10 seconds and check again, retry 30 times 
# if it's still not stopped, exit with error message

echo "check iserver status"
for i in {1..60}
do
    status=$( $MSTR_BIN_FOLDER/mstrctl -s IntelligenceServer gs | grep '</state>' | sed -e 's/<state>\(.*\)<\/state>/\1/' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
    # check if stopped in the status
    if [ "$status" == "stopped" ]; then
        echo "iserver stopped"
        break
    fi
    echo "iserver is still running, retry $i times"
    sleep 10
done


if [ "$status" != "stopped" ]; then
    echo "Failed to stop iserver, aborting."
    exit 1
fi

# 3. start iserver by running command /opt/mstr/MicroStrategy/bin/mstrctl -s IntelligenceServer start
echo "start iserver"
$MSTR_BIN_FOLDER/mstrctl -s IntelligenceServer start
if [ $? -ne 0 ]; then
    echo "Failed to start iserver, aborting."
    exit 1
fi
echo "finsih start iserver"


# 4. query iserver status by running command /opt/mstr/MicroStrategy/bin/mstrctl -s IntelligenceServer gs | grep -oP '(?<=<state can_be_paused="0">).*?(?=</state>)'
# if it's not running, wait for 10 seconds and check again, retry 30 times
# if it's still not running, exit with error message

# echo "check iserver status"
# for i in {1..30}
# do
#     status=$(/opt/mstr/MicroStrategy/bin/mstrctl -s IntelligenceServer gs | grep -oP '(?<=<state can_be_paused="0">).*?(?=</state>)')
#     if [ "$status" == "running" ]; then
#         echo "iserver started"
#         break
#     fi
#     echo "iserver is still stopping, retry $i times"
#     sleep 10
# done

# if [ "$status" != "running" ]; then
#     echo "Failed to start iserver, aborting."
#     exit 1
# fi
