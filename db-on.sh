#!/bin/sh
# Start the PLMS Oracle database and wait until it accepts logins.
docker start plms-oracle >/dev/null
printf 'Waiting for Oracle'
until [ "$(docker inspect -f '{{.State.Health.Status}}' plms-oracle)" = healthy ]; do printf .; sleep 3; done
echo ' ready (give it about 30 more seconds the first time after a reboot)'
