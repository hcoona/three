#!/bin/sh
set -eu

case "$1" in
remove | purge)
  override=/etc/systemd/system/cf-ddns-updater.timer
  if [ ! -e "$override" ] && [ ! -L "$override" ]; then
    deb-systemd-helper purge cf-ddns-updater.timer
  fi
  if [ -d /run/systemd/system ]; then
    systemctl daemon-reload
  fi
  ;;
esac

if [ "$1" = purge ]; then
  rm -f /etc/cf-ddns-updater/cf-ddns-updater.env
  rmdir --ignore-fail-on-non-empty /etc/cf-ddns-updater 2>/dev/null || true
fi
