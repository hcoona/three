# Publisher session and version boundaries

[Three #2350](https://github.com/hcoona/three/issues/2350) identifies
the two jobs and designated R2 scope.

Basis: [Three's hosted baseline](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/docs/adr/0001-publisher-exchange.md) supplies the exchange contract, not the current issuance mechanism. The [local signing decision](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/docs/adr/0002-local-apt-signing.md) and [current profile](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/README.md) take precedence for APT.
Basis: [Version interface and restore](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/README.md#deployment-and-recovery), [diagnostic](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/src/clock-diagnostic.js) and [parent rotation](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/docs/parent-rotation.md#verified-replacement) describe platform assumptions, the distinct clock probe and historical operations, not permission to use them.

## BRK-001

At the configured origin admit only the protected GitHub APT publisher's
first main dispatch attempt and exact requested scope. Missing configuration
or a conflicting legacy binding must stop before identity verification.
A deployment identity cannot issue a session. No caller-selected authority,
alternate origin, broader preset, fallback issuer or parent credential.

## BRK-002

At signing capture recheck the verified identity window and fix the
designated bucket, exact GetObject and PutObject rights and original
lifetime of 1–4200 integral seconds. Return only the matching temporary
triple before its exclusive expiry, never extend it at completion.
The identity may expire after capture. An uncertain signing outcome must
not expose a child, claim definite failure or cause automatic reissuance.

## BRK-003

The separate clock image serves only the dedicated diagnostic route and
only without production parent bindings. Return ordered clock observations
only, never a signing result. The production image must not serve that route.

## BRK-004

The provisioned Worker can start without a selection. An upload alone
cannot change it. A first activation does not designate a recovery target.
Retain every eligible, designated known-good version and restore precisely
the operator's requested one. This is the required platform interface,
not a management endpoint implemented by the credential handler.

## BRK-005

The administrator must qualify the actual protected workflow and origin,
inherited binding sources and rotation, Worker time bounds and effective R2
rights before reliance. Local tests cannot certify the edge, revoke sessions
or establish production compatibility.
