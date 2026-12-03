#!/bin/bash
set -euo pipefail

package=$1
suite=$2
version=$3

case "$suite" in
trixie) image=debian:13 ;;
noble) image=ubuntu:24.04 ;;
resolute) image=ubuntu:26.04 ;;
*) exit 2 ;;
esac

docker run --rm --platform linux/amd64 \
  --mount "type=bind,source=$package,destination=/tmp/cf-ddns-updater.deb,readonly" \
  "$image" bash -euc '
        . /etc/os-release
        test "$VERSION_CODENAME" = "$1"
        test "$(dpkg --print-architecture)" = amd64
        export DEBIAN_FRONTEND=noninteractive
        apt-get -qq update
        apt-get -qq install --no-install-recommends -y /tmp/cf-ddns-updater.deb
        test "$(dpkg-query -W -f="\${Version}" cf-ddns-updater)" = "$2"
        test -x /usr/bin/cf-ddns-updater
        test ! -e /etc/cf-ddns-updater/cf-ddns-updater.env
        test ! -L /etc/systemd/system/timers.target.wants/cf-ddns-updater.timer
        test "$(id -gn cf-ddns-updater)" = cf-ddns-updater
        systemd-analyze verify cf-ddns-updater.service cf-ddns-updater.timer
        status=0
        env -i PATH=/usr/bin:/bin /usr/bin/cf-ddns-updater >/tmp/cf-ddns-smoke 2>&1 || status=$?
        test "$status" = 1
        grep -Fq "The API token is required" /tmp/cf-ddns-smoke
    ' -- "$suite" "$version"
