# Install cf-ddns-updater from APT

Use these instructions once a stable package appears in the
[package repository](https://app.cloudsmith.com/hcoona/r/one).
Packages require an `amd64` installation with systemd and an `x86-64-v2` CPU.

| System           | Distribution | Suite      |
| ---------------- | ------------ | ---------- |
| Debian 13        | `debian`     | `trixie`   |
| Ubuntu 24.04 LTS | `ubuntu`     | `noble`    |
| Ubuntu 26.04 LTS | `ubuntu`     | `resolute` |

## Add the source and install

If you already run the updater from an archive, complete the
[migration steps](#migrate-from-a-manual-systemd-installation) first.
Run the following in your shell. It selects the source for your installed
distribution and suite and restricts APT to this repository's signing key.

```bash
(
    set -eu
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
    fingerprint=EF79662E8352CB283C66181C22C5C03030867BB9
    curl -fsSL https://dl.cloudsmith.io/public/hcoona/one/gpg.22C5C03030867BB9.key -o "$key_dir/key.asc"
    gpg --batch --dearmor -o "$key_dir/key.gpg" "$key_dir/key.asc"
    sudo install -m 0644 "$key_dir/key.gpg" /etc/apt/keyrings/hcoona-one.gpg
    sudo tee /etc/apt/sources.list.d/hcoona-one.sources >/dev/null <<EOF
Types: deb
URIs: https://dl.cloudsmith.io/public/hcoona/one/deb/$ID
Suites: $VERSION_CODENAME
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/hcoona-one.gpg $fingerprint
EOF
    sudo apt-get update
    apt-cache policy cf-ddns-updater
    sudo apt-get install cf-ddns-updater
)
```

If Cloudsmith rotates the signing key, obtain the replacement key and its
fingerprint from the project's announcement. Repeat the source setup with the
announced key URL and fingerprint, replacing both the dedicated keyring and
its `Signed-By` fingerprint. Run `sudo apt-get update` to confirm the new index
signature verifies.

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
    "origin=cloudsmith/hcoona/one,codename=${distro_codename},component=main,site=dl.cloudsmith.io";
};
```

`sudo apt-get remove cf-ddns-updater` stops the packaged timer and service and
keeps the environment file. `sudo apt-get purge cf-ddns-updater` also deletes
that file. Both preserve the dedicated account and administrator-owned systemd
overrides. Manage any full unit overrides in `/etc/systemd/system/` explicitly.

To stop using the repository as well, remove the source file and, if no other
source uses it, the keyring, then run `sudo apt-get update`. Existing DNS records
remain in place.
