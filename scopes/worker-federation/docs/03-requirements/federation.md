# Which release serves an exchange?

Basis: [Serving policy decision](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/docs/adr/0001-publisher-exchange.md#decisions-for-the-model), [combined refinement](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/docs/models/README.md) and [local signing](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/r2-oidc-broker/docs/adr/0002-local-apt-signing.md) define this inherited interaction. [Three's HTTP projection](https://github.com/hcoona/three/blob/4749e62c5ec15b950c2d360965d7e265025153d0/src/private/app/cloudflare-worker-deployer/docs/contracts/README.md#correspondence-with-tla) supplies the wire examples and observation limits.

## FED-001

An edge may see a selected release late or out of order. No request can
use an unselected image, including a fictional bootstrap. Pin each call to
its serving release at dispatch, not the most recent control-plane selection.
Each branch may proceed independently. Neither job gains the other's role.

## FED-002

The two independent HTTP contracts must preserve the modeled admission
decisions and identities of replies. A receipt for another deployment or
a temporary result for another order is not a match. A missing observation
is not a valid rejection. Distinguish the example issuer from a real handler.

## FED-003

An active request can still deliver under the original serving policy after
restore. A delayed selection can reach the edge after restore. A command
can activate after its reply was lost. None of these histories can authorize
a stale signing capture or an expired success. Restoration alone does not
invalidate a child. Require a whole matching history, not independent endpoint
successes or a prefix.
