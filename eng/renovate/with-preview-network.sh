#!/usr/bin/env bash
# Run a lookup on the ephemeral Linux runner. The socket group follows all
# descendants, including Git and package clients outside Renovate's HTTP stack.
set -Eeuo pipefail

if [[ ${RUNNER_ENVIRONMENT:-} != github-hosted ]]; then
  echo 'The network guard requires a disposable GitHub-hosted runner.' >&2
  exit 1
fi

# Keep this group and its rules until VM teardown, including after the
# foreground command exits. Subsequent runner steps use their ordinary group.
group_name="rvpreview-$$"
chain="RVPREVIEW_$$"
runner_uid=$(id -u)
sudo -n groupadd --system "$group_name"
group_id=$(getent group "$group_name" | cut -d: -f3)

for firewall in iptables ip6tables; do
  sudo -n "$firewall" -w -N "$chain"
done

# Some hosted runners resolve names through a local DNS stub. Permit only the
# runner's configured resolvers on port 53 before excluding internal networks.
while read -r resolver; do
  case "$resolver" in
  *:*) firewall=ip6tables ;;
  *) firewall=iptables ;;
  esac
  for protocol in tcp udp; do
    sudo -n "$firewall" -w -A "$chain" -d "$resolver" -p "$protocol" --dport 53 -j ACCEPT
  done
done < <(awk '$1 == "nameserver" {print $2}' /etc/resolv.conf)

sudo -n iptables -w -A "$chain" -m addrtype --dst-type LOCAL -j REJECT
# Non-public IPv4 ranges and the Azure host platform address.
for subnet in 0.0.0.0/8 10.0.0.0/8 100.64.0.0/10 127.0.0.0/8 169.254.0.0/16 \
  172.16.0.0/12 192.0.0.0/24 192.0.2.0/24 192.88.99.0/24 192.168.0.0/16 \
  198.18.0.0/15 198.51.100.0/24 203.0.113.0/24 224.0.0.0/4 240.0.0.0/4 168.63.129.16/32; do
  sudo -n iptables -w -A "$chain" -d "$subnet" -j REJECT
done
sudo -n iptables -w -A "$chain" -p tcp -m multiport --dports 80,443 -j RETURN
for firewall in iptables ip6tables; do
  sudo -n "$firewall" -w -A "$chain" -j REJECT
  sudo -n "$firewall" -w -I OUTPUT 1 -m owner --gid-owner "$group_id" -j "$chain"
done

# Keep the checkout owner's file access and drop supplementary groups and the
# ability to gain privileges. The lookup script builds its own clean tool env.
sudo -n setpriv --reuid "$runner_uid" --regid "$group_id" --clear-groups \
  --no-new-privs --ambient-caps=-all --bounding-set=-all \
  env -i PATH=/usr/bin:/bin LANG=C.UTF-8 python3 - "$@" <<'PYTHON'
import os
import socket
import sys
from pathlib import Path

capability_sets = (line for line in Path("/proc/self/status").read_text().splitlines()
                   if line.startswith("Cap"))
if any(int(line.split()[1], 16) for line in capability_sets):
    raise SystemExit("Unexpected process capabilities in the preview.")

# Check the effective kernel rule using only a listener this process owns.
with socket.socket() as listener, socket.socket() as client:
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    client.settimeout(2)
    if client.connect_ex(listener.getsockname()) == 0:
        raise SystemExit("The preview process can still reach a local listener.")
os.execvp(sys.argv[1], sys.argv[1:])
PYTHON
