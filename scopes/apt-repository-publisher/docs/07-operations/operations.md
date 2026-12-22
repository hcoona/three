# Publish a signed APT repository to Cloudflare R2

The .NET 11 CLI takes built Debian binary packages and publishes one at a time
to an R2 bucket. Readers use a public HTTPS repository URL. The publisher
uses R2's authenticated S3 endpoint. Its durable state consists of the signed
`InRelease`, immutable Packages indexes and immutable DEBs. See the
[publication and recovery model](../04-contracts/publishing.md#publication-and-recovery).

## Prepare the repository

1. Choose an R2 bucket for the repository and a public read hostname for that
   bucket. The CLI publishes at the bucket root. Supply an R2 S3 access key
   scoped to that bucket with object read and write access.
   [R2 S3 credentials](https://developers.cloudflare.com/r2/api/tokens/),
   [public buckets and custom domains](https://developers.cloudflare.com/r2/buckets/public-buckets/).
2. Have readers trust the signing key through an independent channel. Export
   the public key to a binary OpenPGP keyring, for example with
   `gpg --export "$FINGERPRINT" > archive.gpg`. Configure the corresponding
   secret key in the publisher's GnuPG home or agent. The CLI verifies every
   existing and newly signed release against the supplied public keyring.
3. Plan each suite's complete list of components and concrete architectures
   before the first commit. For example, use `main,contrib` and `amd64,arm64`.
   The CLI checks this layout against the signed release on every update.
   An `Architecture: all` package goes into every advertised native index of
   the selected component. A suite is initialized from an absent `InRelease`
   or resumed from this publisher's compatible signed layout.
4. Serve `dists/*/InRelease` fresh from the origin. Cache successful immutable
   `by-hash/SHA256/*` and `pool/*` responses, and set the cache TTL for a 404
   on those paths to zero. R2's S3 endpoint reads the origin directly. The
   public domain's cache can retain a negative response after publication.
   [R2 consistency and caching](https://developers.cloudflare.com/r2/reference/consistency/#caching).

## Run the CLI

Use Linux with the repository's .NET 11 SDK, `dpkg`, `dpkg-deb`, `gpg` and
`gpgv`. From the source checkout, run:

```sh
dotnet publish scopes/apt-repository-publisher/src/AptRepositoryPublisher.csproj \
  -c Release -p:RestoreLockedMode=true -o ./artifacts/apt-publisher

dotnet ./artifacts/apt-publisher/AptRepositoryPublisher.dll publish \
  --endpoint "https://$R2_ACCOUNT_ID.r2.cloudflarestorage.com" \
  --bucket example-apt --suite stable --components main,contrib --component main \
  --architectures amd64,arm64 --signing-key "$FINGERPRINT" --keyring ./archive.gpg \
  -- ./artifacts/example_1.0_all.deb
```

Set `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in the publisher process.
Temporary credentials can include `AWS_SESSION_TOKEN`. GnuPG honors
`GNUPGHOME`. For noninteractive signing with a passphrase-protected key,
supply `APT_SIGNING_PASSPHRASE` through the runner's secret environment.
The production endpoint is HTTPS. Loopback endpoints support isolated tests.

Each DEB is snapshotted locally, inspected with Debian tools and hashed with
SHA-256. The pool path is bound to the package name, Debian version and
architecture across every suite and component. Versions that compare equal
share one path. For example, `1.0`, `0:1.0` and `1.0-0` all use `1.0` in
the filename. The signed Packages entry preserves the original `Version`
field from the DEB. [Debian version comparison](https://www.debian.org/doc/debian-policy/ch-controlfields.html#version).

Uploading the same bytes again succeeds. Different bytes for that identity cause a conflict, even
when an earlier upload reached the pool and crashed before committing its
release. Publish different bytes with a new package version.

The CLI creates packages and By-Hash indexes with `If-None-Match: *` and
checks existing bytes after a conflict. It generates uncompressed and gzip
Packages indexes for each slot. After these objects exist, it creates
`dists/<suite>/InRelease` with the same create-only condition or replaces it
with `If-Match` using the exact ETag from the verified base read. A stale
validator or ambiguous write sends the publisher back to the origin. The
release is the only commit pointer. The ETag guards the write, and the
OpenPGP signature and SHA-256 digests authenticate what APT reads. When R2
rate-limits a write with HTTP 429, the publisher rereads the affected object
and retries with backoff.
[R2 conditional writes](https://developers.cloudflare.com/r2/reference/consistency/#conditional-writes),
[R2 write rate limits](https://developers.cloudflare.com/r2/platform/limits/#footnotes).

Multiple file arguments commit in order. If an input fails or a run is
interrupted, rerun the same files. The batch has a one-hour deadline by
default. Set `--timeout-seconds` to change it. On timeout the CLI exits with
status 1. A rerun confirms previously committed inputs from the signed
catalog. Keep immutable objects indefinitely, including each older index.
The CLI uses single-part object uploads within
[R2's object limits](https://developers.cloudflare.com/r2/platform/limits/).

## Configure an APT client

Install the trusted public keyring at `/etc/apt/keyrings/example.gpg`, readable
by APT, and place the following in `/etc/apt/sources.list.d/example.sources`.
Substitute the bucket's public HTTPS hostname.

```text
Types: deb
URIs: https://packages.example.org/
Suites: stable
Components: main contrib
Signed-By: /etc/apt/keyrings/example.gpg
By-Hash: force
```

Run `apt-get update` and install a published package by name. The supported
reader uses the signed `InRelease`, reads the index at the advertised hash
and downloads the DEB from the index's `Filename`. The writer serves immutable
index objects at their By-Hash paths. Clients that require mutable named
indexes or detached Release signatures are outside this format.
[Debian repository format](https://wiki.debian.org/DebianRepository/Format).

## Upstream GitHub Actions workflow

This workflow stays on Three's upstream history. This migration branch is
not an eligible source. The example describes an authorized operator's
release procedure, not a development test or permission to publish.

The [reusable workflow](https://github.com/hcoona/three/blob/5fb7d9449af0724519c48e3fdae9eff516b37cb3/.github/workflows/apt-repository-publisher.yml)
consumes a named artifact from the same run. Pin a commit on this repository's
`main` history that contains the workflow. The job checks that the called
revision belongs to upstream `main`, then builds that exact revision before
loading signing or storage credentials. Configure the caller
repository's protected Environment with `R2_ACCESS_KEY_ID`,
`R2_SECRET_ACCESS_KEY`, `APT_SIGNING_KEY_BASE64` (base64 of the secret key
export) and, for an encrypted key, `APT_SIGNING_PASSPHRASE`. The workflow
creates and removes a temporary GnuPG home. The optional `timeout-minutes`
input defaults to 60 and bounds the whole job, including setup.

```yaml
jobs:
    publish:
        needs: build-debs
        permissions:
            actions: read
            contents: read
        uses: hcoona/three/.github/workflows/apt-repository-publisher.yml@<full-commit-sha>
        with:
            artifact: built-debs
            environment: apt-production
            r2-account-id: ${{ vars.R2_ACCOUNT_ID }}
            bucket: example-apt
            suite: stable
            components: main,contrib
            component: main
            architectures: amd64,arm64
            signing-fingerprint: ${{ vars.APT_SIGNING_FINGERPRINT }}
```
