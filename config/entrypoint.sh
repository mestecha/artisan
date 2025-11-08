#!/bin/sh
# ensure entrypoint directories exist
# create log directories
mkdir -p /var/log/nginx
mkdir -p /var/log/supervisor
# start supervisor
exec /usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf

