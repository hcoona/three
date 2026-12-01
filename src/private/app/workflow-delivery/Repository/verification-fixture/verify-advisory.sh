#!/usr/bin/env bash
set -eu
printf '%s\n' 'Intentional advisory failure after native runner setup.' >&2
exit 7
