# Tracing a change

Basis: [Engineering authority](../../../../repo/docs/02-architecture/adr/0014-engineering-authority.md#decision), [development obligations](../../../../repo/docs/03-requirements/development.md#dev-001) and [decision lookup](../../../../repo/docs/01-governance/document-governance.md#before-asking-for-a-decision). The commands and fields are an implementation choice.

## ENG-008

From one trusted, stable checkout a developer can follow a scoped
requirement through its acceptance mapping, identify its implementation
and witness owners and find accepted decisions with a live current rule
and a qualified harness link. Names are local to a scope. A test can
belong to the declaring or an enclosing scope. An implementation can
belong elsewhere. An automated harness requires an automated route in
the linked scope. A review never asserts execution. An inactive record
cannot supply a current rule.

A contributor starting from a path can also find the local context,
enclosing guides and active decisions in those scopes, the direct
obligations and any explicit references to the file, including from
other scopes. Do not inherit through participation or confuse a direct
group with the nearest parent. Do not infer semantic relevance or
affected tests from these links.

Both [trace operations](../04-contracts/trace.md) require the same complete
workspace and document verification before publication. Withhold the trace
on failure, even for an unrelated focus. Preserve the independent local
[context](first-version.md#eng-001) command. Check the
[paired cases](../06-acceptance/trace.md#eng-008).
