# cf-ddns-updater

Update Cloudflare DNS records when the public IP address of your connection changes. Each invocation reconciles A records and, by default, AAAA records, then exits.

## Downloads

Extract the archive for your operating system and CPU architecture from the [GitHub Releases page](https://github.com/hcoona/three/releases). The NativeAOT executable includes its .NET runtime.

The x64 archives require an `x86-64-v2` CPU. [Microsoft's .NET 11 hardware requirements](https://learn.microsoft.com/en-us/dotnet/core/compatibility/jit/11/minimum-hardware-requirements)

| Archive suffix       | Platform          | Support    |
| -------------------- | ----------------- | ---------- |
| `linux-x64.tar.gz`   | Linux x64         | Supported  |
| `win-x64.zip`        | Windows x64       | Supported  |
| `linux-arm64.tar.gz` | Linux ARM64       | Build only |
| `osx-arm64.tar.gz`   | Apple Silicon Mac | Build only |
| `osx-x64.tar.gz`     | Intel Mac         | Build only |

Build-only downloads carry no runtime or deployment support commitment. Both Linux archives include systemd examples. The systemd deployment instructions apply to Linux x64.

For package-managed installations, see [Install from APT](https://github.com/hcoona/three/blob/79814d72d4830154e94835ad913421d30ee0c3ca/src/public/app/cf-ddns-updater/docs/apt.md).

## Configuration

Create a Cloudflare API token with read access to zones and read and edit access to DNS records. Restrict its resources to the zones you intend to update. Keep the token out of repositories, example files and logs.

Set these environment variables in the process that launches the updater.

| Variable                                      | Value                                                                    |
| --------------------------------------------- | ------------------------------------------------------------------------ |
| `HCOONA_CLOUDFLARE_DDNS_UPDATER_API_TOKEN`    | Your Cloudflare API token                                                |
| `HCOONA_CLOUDFLARE_DDNS_UPDATER_DOMAINS`      | Comma-separated hostnames, such as `home.example.com,photos.example.com` |
| `HCOONA_CLOUDFLARE_DDNS_UPDATER_DISABLE_IPV6` | Optional. Set to `true` to skip IPv6 discovery and AAAA updates          |

An existing record must be DNS-only. A CNAME at the target name, duplicate records of the target type or a proxied target causes that update to fail.

## Run once

From the extracted directory on Linux, or when trying a macOS build, run `./cf-ddns-updater` with the variables set in the shell environment. From PowerShell on Windows, set the variables using `$env:VARIABLE_NAME` and run `.\cf-ddns-updater.exe`. The program exits with a nonzero status when configuration or reconciliation fails.

## Run on a Linux x64 timer

1. Create a dedicated system user and group named `cf-ddns-updater`, without an interactive login.
2. Install the executable as `/usr/local/bin/cf-ddns-updater` with mode `0755`.
3. Copy `cf-ddns-updater.env.example` to `/etc/cf-ddns-updater/cf-ddns-updater.env`. Set the actual values and restrict the file to the administrator, for example with owner `root` and mode `0600`. The system service manager reads this file before starting the service.
4. Copy the service and timer examples to `/etc/systemd/system/` as `cf-ddns-updater.service` and `cf-ddns-updater.timer`. Reload the units with `sudo systemctl daemon-reload`.
5. Run `sudo systemctl start cf-ddns-updater.service` to verify the configuration before scheduling it. Inspect the result with `journalctl -u cf-ddns-updater.service`.
6. Run `sudo systemctl enable --now cf-ddns-updater.timer` to schedule future updates.

## Upgrade or remove

To upgrade a manual installation, replace the executable with the one from the new archive. For systemd, stop the timer and service before replacing the executable and preserve the environment file. Apply updates from the new service and timer examples to the installed units, accounting for local customizations. Run `sudo systemctl daemon-reload` and start the timer again.

To remove a systemd installation, disable and stop the timer, stop the service, remove the installed executable and unit files, then run `sudo systemctl daemon-reload`. Remove the environment file and dedicated account when you no longer need them. Revoke the Cloudflare token if it has no other users. Removing the updater leaves existing DNS records in place.
