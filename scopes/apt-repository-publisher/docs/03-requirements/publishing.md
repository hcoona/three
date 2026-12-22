# Append-only publication

Basis: [Three's inherited publication and recovery contract](https://github.com/hcoona/three/blob/5fb7d9449af0724519c48e3fdae9eff516b37cb3/src/private/app/apt-repository-publisher/README.md#publication-and-recovery), [operator interface](https://github.com/hcoona/three/blob/5fb7d9449af0724519c48e3fdae9eff516b37cb3/src/private/app/apt-repository-publisher/docs/operations.md) and [command entry](https://github.com/hcoona/three/blob/5fb7d9449af0724519c48e3fdae9eff516b37cb3/src/private/app/apt-repository-publisher/Program.cs).

The implementation landed in [Three #2325](https://github.com/hcoona/three/pull/2325). The [proposal](https://github.com/hcoona/three/issues/2299) motivates these local IDs; its checklist is not a new support or publication grant.

## APT-001

A successful call must have the requested bytes in every requested index
slot. An `all` archive goes into every advertised architecture of the
chosen component. A prior upload or a listing in another component is
not success. Preserve concurrent additions on a stale write and verify
the origin after an ambiguous result before claiming success.

## APT-002

One package name, Debian version and architecture identify immutable
bytes across components and suites. Preserve the submitted version in
the index but treat Debian-equivalent spellings as one identity. Even a
staged archive left by an interrupted publisher excludes conflicting bytes.

## APT-003

An APT reader holding an earlier signed release must still be able to
fetch its By-Hash indexes and their packages after a later commit. Verify
signed metadata, sizes and digests. Never commit references to unstaged
content. Mutable index paths and detached signatures are outside the format.

## APT-004

Commit multiple files in order, not as a batch transaction. On a
publication timeout return failure with guidance to rerun the same inputs.
Do not skip over a blocked file. A rerun must reconcile committed inputs
and continue through the remainder when service recovers.

## APT-005

Retain the [origin and client conditions](../07-operations/operations.md)
and [supported client matrix](../../README.md#implementation-and-client-checks).
Real origin, cache, host and release behavior require separate authorization
and observations. The migration history is not a release source.

## APT-006

The [inherited entry point](https://github.com/hcoona/three/blob/5fb7d9449af0724519c48e3fdae9eff516b37cb3/src/private/app/apt-repository-publisher/Program.cs) must remain usable from
the built payload. Help succeeds without configuration. Missing arguments
return a usage error before any publication.
