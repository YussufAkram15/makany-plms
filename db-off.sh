#!/bin/sh
# Stop the PLMS Oracle database (data is kept) to free about 2 GB of RAM.
docker stop plms-oracle >/dev/null && echo 'Oracle stopped, memory freed.'
