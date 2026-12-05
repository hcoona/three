# Result and Process-Protocol Requirements

## V2-REQ-030: Versioned Result and Exit Status

Every terminal authentication result emitted by V2 uses one versioned structured
protocol for success and failure. A designated process exit controller confirms
delivery when it observes the writer's report that the entire stdout result was
written, then checks that the monotonic process time is **strictly before** the
applicable delivery cutoff. This confirmation fixes the exit status at zero for
success or the documented nonzero typed-failure status. The payload carries the
specific outcome. Cleanup, diagnostics and later expiry preserve the confirmed
status.

A failed write or a cutoff reached without confirmation yields the documented
transport-failure status. Equality with the cutoff counts as expiry.
Authentication result commitment, a successful native write, publication of its
report, and complete bytes visible to the caller can all precede confirmation.
Even an early report yields transport failure if the controller first checks it
at or after cutoff. Callers use the exit status together with the structured
result and discard stdout for any transport-failure status.

A success with a persistence warning remains success. Operating-system termination or
incomplete or malformed output is not a normally emitted typed failure. The concrete
nonzero values and serialized schema are not selected here.

## V2-REQ-031: Complete Success Metadata

A successful result must return one access token and preserve its token type,
provider-reported expiration time, provider-observed account email, actual tenant and
authority, provider-reported scope metadata, acquisition mechanism, and interaction
classification. Correlation metadata must be included when available. Public account
metadata must identify the account by its provider-observed email, without exposing
stable provider account identifiers.

Expiration is metadata, not a guarantee that the token remains valid for the duration of
a downstream operation. V2 defines no minimum remaining token lifetime.

## V2-REQ-032: Caller-Action Failure Taxonomy

The first version must distinguish invalid requests, required interaction, account
ambiguity, identity-validation failure, cancellation, denial, mechanism unavailability,
temporary unavailability, timeout, and internal failure. Provider and platform exception
types must not define the public taxonomy. Additional causes, including consent
requirements and the origin of transient failures, must be conveyed as safe reason
details rather than parallel top-level outcomes.

The outcome vocabulary is `success`, `invalid_request`, `interaction_required`,
`account_ambiguous`, `identity_validation_failed`, `cancelled`, `denied`,
`mechanism_unavailable`, `temporarily_unavailable`, `timeout`, and `internal_failure`.
There is no separate account-not-found, interaction-blocked, consent, claims-challenge,
cache, or integrity outcome. Serialization field names are not frozen by this vocabulary.

## V2-REQ-033: Opaque Access Tokens

Identity correctness must not depend on parsing access-token claims. Access tokens must
be treated as opaque bearer material.

The only permitted local token interpretation is the opt-in validation observation
under [`V2-REQ-038`](#v2-req-038-local-token-shape-validation-observation). It never
contributes to identity, scope, or result correctness.

## V2-REQ-034: Output Discipline

For an authentication invocation, stdout must be reserved for one terminal result in the
versioned structured protocol, including invalid-request outcomes. Human prompts, usage
text, and diagnostics must use separate, explicitly designated channels. The first
version must not provide alternative raw-token, header, or human-status output modes.

Non-authentication help entry points are outside the authentication stdout protocol.

## V2-REQ-035: Authentication Material Containment

Only a validated success result may expose an access token to the caller. Refresh tokens,
ID tokens, authorization codes, and reusable authentication artifacts must not be
returned. Authentication secrets must be confined to the authorized success field and
the provider, operating-system, or owned user-interaction channels required for
authentication. They must not appear in command-line arguments, logs, telemetry, or
V2-generated diagnostic, exception, or crash output.

## V2-REQ-036: Account and Host Identifier Privacy

V2 must exclude the following from its diagnostics, logs, exception output, and
telemetry:

- raw request and provider-observed account emails, and stable identifiers derived from
  them;
- stable provider account identifiers;
- tenant identifiers;
- Windows security and logon-session identifiers;
- machine names;
- local paths that can contain a user name.

Necessary authentication processing and secure authentication state may retain these
values. The command-line request and structured success result may carry them as
required by their respective contracts.

This does not promise to hide command-line arguments from local process inspection.

## V2-REQ-037: Supported Protocol Compatibility

An update of Unofficial Microsoft Entra Authentication CLI must preserve the published request and result
contract of every protocol major version it continues to support, including accepted
argument meanings, defined result fields and outcomes, and exit-status semantics.
Breaking contract changes require a different protocol major version. This does not
promise indefinite support for an older protocol or compatibility with official
AzureAuth.

This preserves the calling contract of an unchanged adapter while its protocol major
remains supported. Protocol versioning is distinct from the V2 product-generation name.

## V2-REQ-038: Local Token-Shape Validation Observation

Integration validation needs to establish that a delivered access token has the expected
shape without exposing token material to evidence. V2 may therefore provide a local,
explicitly opted-in observation of a validated success token's shape.

The observation must:

- run only when the caller explicitly enables local diagnostics for that request;
- examine only the token of a validated success, and only after the complete result has
  been written to stdout;
- emit to the local diagnostic channel only fixed categories, such as format and the
  presence of expected claims, plus the provider-reported expiration and the remaining
  lifetime derived from it, which are non-token metadata already present in the success
  result; never token text, header or payload content, claim values, token length or
  hash, or account or tenant identifiers;
- be bounded in the input it examines and the work it performs; and
- never be exported over a network, change the result or exit status, or delay result
  delivery.

The observation is unverified and is not evidence of signature validity, identity, scope
satisfaction, or resource acceptance. Opaque or unreadable tokens remain valid results
under `V2-REQ-033`.
