#!/bin/bash

# PG_HBA_CONF="/opt/mstr/MicroStrategy/install/Repository/pgdata/pg_hba.conf"
HOME_DIR="/home/mstr"
source $HOME_DIR/constant.sh
BIN_FOLDER="/opt/mstr/MicroStrategy/install/Repository/bin"

echo "update $PG_HBA_CONF"
LINE_TO_ADD="host	all		all	    0.0.0.0/0   trust"

# check if the line already exists in the file
if grep -Fxq "$LINE_TO_ADD" "$PG_HBA_CONF"; then
    echo "the line to add already exists in $PG_HBA_CONF"
else
    echo "add to $PG_HBA_CONF"
    echo "$LINE_TO_ADD" | sudo tee -a "$PG_HBA_CONF" > /dev/null
    
    #  check if added successfully
    if grep -Fxq "$LINE_TO_ADD" "$PG_HBA_CONF"; then
        echo "successfully added $PG_HBA_CONF"
    else
        echo "failed to add  $PG_HBA_CONF"
        exit 1
    fi
fi

# reload configuration
echo "reload configuration"
cd $BIN_FOLDER
./mstr_pg_ctl reload