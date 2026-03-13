#!/bin/bash


IP="10.244.16.59"
HOSTNAME="jfrog.internal.microstrategy.com"
WHNAME="ts-pgsql11.labs.microstrategy.com"
WHIP="10.27.10.38"

# check if hostname in /etc/hosts
# if exists, skip else: add
if grep -q "$HOSTNAME" /etc/hosts; then
    echo "$HOSTNAME already exists in /etc/hosts, no need to add"
else
    echo "$HOSTNAME does not exist in /etc/hosts, add it"
    echo "$IP $HOSTNAME" | sudo tee -a /etc/hosts > /dev/null
fi


# # else: add IP nexus.internal.microstrategy.com
# echo "add nexus.internal.microstrategy.com to /etc/hosts"
# echo "$IP $HOSTNAME" | sudo tee -a /etc/hosts > /dev/null
    
if grep -q "$IP $HOSTNAME" /etc/hosts; then
    echo " $IP $HOSTNAME is successfully added to  /etc/hosts."
else
    echo "fails to add  $IP $HOSTNAME to /etc/hosts"
fi


# check if 10.27.10.38  in /etc/hosts , if exists, skip ,else add it
if grep -q "$WHNAME" /etc/hosts; then
    echo "$WHNAME already exists in /etc/hosts, no need to add"
else
    echo "$WHNAME does not exist in /etc/hosts, add it"
    echo "$WHIP $WHNAME" | sudo tee -a /etc/hosts > /dev/null
fi

echo "update successfully"