#!/bin/sh
set -eu

if [ "$1" = remove ] && [ -d /run/systemd/system ]; then
  for unit in cf-ddns-updater.timer cf-ddns-updater.service; do
    override="/etc/systemd/system/$unit"
    if [ ! -e "$override" ] && [ ! -L "$override" ]; then
      deb-systemd-invoke stop "$unit"
    fi
  done
fi
