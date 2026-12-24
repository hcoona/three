# Refining the exchange

The [contract](../../specs/ExchangeContract.tla) starts idle at tick zero.
Dispatch pins a release. Each [protocol lane](../../specs/BrokerExchangeProtocol.tla)
projects received, verified and prepared to pending. Submission records
identity time and the precise order; issue and delivery are separate.
Rejection before admission can stutter. An issued result can be lost.
The [permission relation](../../specs/ExchangePolicy.tla) checks whole
presets against the requested set, serving policy and parent. A put-only
request can be expressible at the abstract level yet have no exact preset.
Read and list in the predecessor model are not an APT fallback.

## Local APT signing

[Local signing](../../specs/ExchangeLocalSigning.tla) admits the write
preset only. After verification and request checks, `exchange` takes
a fresh observation and rechecks the identity window with a 250 ms margin
at both ends. `Submit` and `Freeze` represent one synchronous capture.
Time passing between them can only abandon that order. Freeze the UTC
second by flooring milliseconds, not by reading time again after signing.

`issue` encodes an HS256 JWT with type JWT. Use the parent identifier as
issuer, account ID as subject and that account's default R2 S3 hostname as
audience. Include the fixed bucket, exactly GetObject and PutObject,
capture second and exclusive expiry; omit extra scopes or paths. Sign
with Web Crypto using the UTF-8 S3 secret string, not hex-decoded bytes.
Return the identifier, the lowercase SHA-256 hex of the compact JWT as
child secret and standard base64 of `jwt/` plus that JWT as session token.
Treat the JWT and token as credentials. Equal inputs in a second need
not give distinct sessions. Model call IDs correlate replies only.

Signing completion can stutter after identity expiry. A second trusted
clock observation must be integral, nondecreasing and, including the
margin, strictly before child expiry. Only then can `Commit` deliver.
Otherwise suppress the result. `observeClock` yields to a timer and checks
for an advance; the diagnostic image measures the two intervals with
synthetic data. Neither establishes a hosted clock-error bound.

The inherited finite checks use one or two calls, ticks 0–3, an exclusive
token end at 2 in lifecycle cases and a two-tick child. They cover
permission subsets, restrictive parents, overlap and original expiry.
Progress assumes fair per-call execution, a compatible serving revision,
timely successful signing or issuer service and loss-free delivery with
a fixed clock. See the [original fixtures and faults](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/docs/models/README.md)
and [combined histories](../../../worker-federation/docs/05-design/federation.md).
