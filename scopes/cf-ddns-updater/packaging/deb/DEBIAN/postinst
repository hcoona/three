#!/bin/sh
set -eu

if [ "$1" = configure ]; then
  if ! getent group cf-ddns-updater >/dev/null; then
    addgroup --quiet --system cf-ddns-updater
  fi
  if ! getent passwd cf-ddns-updater >/dev/null; then
    adduser --quiet --system --no-create-home --home /nonexistent \
      --ingroup cf-ddns-updater cf-ddns-updater
  fi

  # Track the vendor timer's enablement links without creating any links.
  deb-systemd-helper update-state cf-ddns-updater.timer
  if [ -d /run/systemd/system ]; then
    systemctl daemon-reload
  fi
fi
