#!/usr/bin/env bash
set -Eeuo pipefail

: "${GNUPGHOME:?missing GnuPG home}"
: "${APT_SIGNING_FINGERPRINT:?missing signing fingerprint}"
: "${APT_SIGNING_PASSPHRASE:?missing signing passphrase}"
keyring=${1:?missing reviewed public keyring}
work=$(mktemp -d "$GNUPGHOME/preflight.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
printf 'APT repository signing preflight\n' >"$work/release"
gpg --batch --no-tty --local-user "$APT_SIGNING_FINGERPRINT" --digest-algo SHA256 \
  --pinentry-mode loopback --passphrase-fd 0 --output "$work/InRelease" --clearsign \
  -- "$work/release" <<<"$APT_SIGNING_PASSPHRASE"
gpgv --keyring "$keyring" --output "$work/verified" -- "$work/InRelease"
cmp "$work/release" "$work/verified"
