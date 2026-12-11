# Install cf-ddns-updater from APT

The APT source is `https://apt.shuaizhang.cc/`. Use the portable archives until
the first APT release is announced. Packages require `amd64`, systemd and an
`x86-64-v2` CPU.

| System           | Distribution | Suite      |
| ---------------- | ------------ | ---------- |
| Debian 13        | `debian`     | `trixie`   |
| Ubuntu 24.04 LTS | `ubuntu`     | `noble`    |
| Ubuntu 26.04 LTS | `ubuntu`     | `resolute` |

## Add the source and install

The [APT repository signing key](apt-signing-key.asc) is published in the source
repository. Its full fingerprint is `925B55D1DE682E8BAE995354F41ADA30AF9FD046`.
APT uses that fingerprint to select the trusted signer from the keyring.
If you already run the updater from an archive, complete the
[migration steps](#migrate-from-a-manual-systemd-installation) first.

```bash
(
    set -eu
    APT_KEY_URL=https://raw.githubusercontent.com/hcoona/three/main/src/public/app/cf-ddns-updater/docs/apt-signing-key.asc
    APT_KEY_FINGERPRINT=925B55D1DE682E8BAE995354F41ADA30AF9FD046
    . /etc/os-release
    case "$ID/${VERSION_CODENAME:-}/$(dpkg --print-architecture)" in
        debian/trixie/amd64 | ubuntu/noble/amd64 | ubuntu/resolute/amd64) ;;
        *) printf 'Unsupported distribution, suite or architecture.\n' >&2; exit 1 ;;
    esac
    sudo apt-get update
    sudo apt-get install ca-certificates curl gpg
    sudo install -d -m 0755 /etc/apt/keyrings
    key_dir=$(mktemp -d)
    trap 'rm -rf "$key_dir"' EXIT
    curl -fsSL "$APT_KEY_URL" -o "$key_dir/key.asc"
    gpg --batch --dearmor -o "$key_dir/key.gpg" "$key_dir/key.asc"
    sudo install -m 0644 "$key_dir/key.gpg" /etc/apt/keyrings/hcoona-apt.gpg
    sudo tee /etc/apt/sources.list.d/hcoona-apt.sources >/dev/null <<EOF
Types: deb
URIs: https://apt.shuaizhang.cc/
Suites: $VERSION_CODENAME
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/hcoona-apt.gpg $APT_KEY_FINGERPRINT
By-Hash: force
EOF
    sudo apt-get update
    apt-cache policy cf-ddns-updater
    sudo apt-get install cf-ddns-updater
)
```

When the signing key rotates, use the replacement URL and fingerprint from the
project's announcement and repeat the source setup. Verify that `apt-get update`
accepts the new signature before relying on the source.

## Configure and start

The package installs `/usr/bin/cf-ddns-updater` and the vendor service and
timer. Installation leaves the timer disabled on first install. Create the
configuration file on a fresh installation and enter the values described in
[Configuration](../README.md#configuration).

```bash
sudo install -d -m 0755 /etc/cf-ddns-updater
sudo install -m 0600 /usr/share/doc/cf-ddns-updater/examples/cf-ddns-updater.env.example \
    /etc/cf-ddns-updater/cf-ddns-updater.env
sudoedit /etc/cf-ddns-updater/cf-ddns-updater.env
sudo systemctl start cf-ddns-updater.service
sudo journalctl -u cf-ddns-updater.service -n 30
sudo systemctl enable --now cf-ddns-updater.timer
```

Use `systemctl edit cf-ddns-updater.timer` or
`systemctl edit cf-ddns-updater.service` for local overrides. The environment
file must remain readable only by root. The updater runs as the dedicated
`cf-ddns-updater` account after systemd reads the file.

## Migrate from a manual systemd installation

1. Inspect the active units with
   `systemctl cat cf-ddns-updater.service cf-ddns-updater.timer`. Record whether
   the timer is enabled and save any local overrides.
2. Run `sudo systemctl disable --now cf-ddns-updater.timer` and
   `sudo systemctl stop cf-ddns-updater.service`.
3. Move the manual executable from `/usr/local/bin/cf-ddns-updater` and the
   manual `.service` and `.timer` files from `/etc/systemd/system/` to a backup
   directory outside the systemd search path. Those files otherwise take
   precedence over the packaged ones. Keep the dedicated account and the
   root-owned `/etc/cf-ddns-updater/cf-ddns-updater.env` with mode `0600`.
4. Install from APT. Run `sudo systemctl daemon-reload` and reapply the local
   customizations as drop-ins. Confirm that the service runs
   `/usr/bin/cf-ddns-updater` with
   `systemctl show -p FragmentPath -p ExecStart cf-ddns-updater.service`.
5. Start the service once and inspect its journal. Re-enable and start the timer
   if it was enabled before migration.

## Upgrade or remove

Run `sudo apt-get update` and then
`sudo apt-get install --only-upgrade cf-ddns-updater`. Upgrades preserve the
environment file, dedicated account, timer enablement, and local drop-ins.

If you use `unattended-upgrades`, you can opt into this origin by adding the
following to a local file in `/etc/apt/apt.conf.d/`. This allows packages from
this repository and the installed suite. Check the resulting allowlist and
candidate with `sudo unattended-upgrade --dry-run --debug`.

```text
Unattended-Upgrade::Origins-Pattern {
    "codename=${distro_codename},component=main,site=apt.shuaizhang.cc";
};
```

`sudo apt-get remove cf-ddns-updater` stops the packaged timer and service and
keeps the environment file. `sudo apt-get purge cf-ddns-updater` also deletes
that file. Both preserve the dedicated account and administrator-owned systemd
overrides. Manage any full unit overrides in `/etc/systemd/system/` explicitly.

To stop using the repository as well, remove the source file and, if no other
source uses it, the keyring, then run `sudo apt-get update`. Existing DNS records
remain in place.
