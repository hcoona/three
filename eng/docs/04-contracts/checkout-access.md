# Checkout access and project discovery

Both commands need individual paths. Only
[verification](../02-architecture/ownership.md#eng-002--catalog-verification)
needs a checkout-wide inventory. For example, a lookup in Orders can
succeed when an unreadable sibling prevents complete enumeration.

## Checkout and path

Identify the Git worktree containing the caller's original working
directory, for example with [`git rev-parse --show-toplevel`](https://git-scm.com/docs/git-rev-parse).
Keep both locations. The worktree root anchors [catalog evaluation](catalog-evaluation.md),
registration paths and enumeration. The caller's directory anchors
relative arguments. If the worktree cannot be established, report that
failure. The installed tool's location supplies neither anchor.

Resolve a raw path to a sequence of names below the root, its file or
directory kind and the directories visited along the way. Preserve the
actual spelling on disk. For the [path model](../../specs/ContextPaths.tla),
use the resolved suite as the abstract `tests` segment and keep any
distinct sibling separate. `path` contains the final sequence and `via`
includes directories removed by later `..` segments.

- Check each segment, including any part of the route below the root
  that leads to the caller. Check the leaf itself. An intermediate file,
  missing segment, link, junction or unreadable directory blocks traversal.
  Stop before leaving the checkout, even if a later segment returns.
- Only an existing, permitted directory can be traversed and then left
  with `..`. For `Orders/docs/../src/File.cs`, check `docs` before
  removing it. Use the final directory chain for guidance.
- Use the same checks for registered paths, enumerated candidates, test
  roots and supporting files. Never follow a directory link to discover
  more files. Keep the [comparison keys](../../verification/README.md#case-collisions)
  separate from the filesystem's resolution of an actual argument.
  Registered roots and project paths must match the on-disk spelling
  used for ownership, even on a case-insensitive filesystem. Use the
  containing directory's entries to recover spelling after the host
  resolves a segment. If a misspelled registration resolves to the same
  directory, it still prevents [fallback to an ancestor](../06-acceptance/first-version.md#case-collisions).

## Observations at a path

Establish the [path boundary](../03-requirements/first-version.md#path-boundaries)
and retain the location of any failed segment. Distinguish these outcomes
before interpreting the contents.

| Observation | Evidence available to the caller |
| --- | --- |
| Confirmed absence | No file at the checked path. A complete parent lookup or an unambiguous missing-file result establishes the absence. |
| Prohibited path | The path violates a placement or link rule. Identify the violation without following the link. |
| Incomplete read | Access failed, the read stopped early or a required input was unavailable. Keep the failing path and cause. |
| Complete read | Interpret the bytes and relevant supporting files. Preserve the difference between malformed content and an I/O failure. |

An [existence flag](../../verification/catalog-inputs.md#file-observations)
alone cannot establish absence. A direct observation lets ENG-001
resolve claims even when a specific primary project is known to be
missing. ENG-002 withholds its list of missing registered files until
[enumeration finishes](../03-requirements/first-version.md#discovery).

## Directory evidence

Check each registered root independently of the files discovered there.
Only inspect its direct `tests/` after establishing the root. Preserve
the path and observation even when no usable suite can be returned.

| Observation | Registered root | Local test directory |
| --- | --- | --- |
| Directory | Use the boundary. | Consider it for [local lookup](../03-requirements/first-version.md#lookup-outcomes). |
| Confirmed absence | Report a missing root. | No suite. |
| Prohibited route | Reject the path. | Report the defect and omit the suite. |
| Unreadable or unobserved | Report incomplete evidence. | Report the gap and omit the suite. |

[DirectoryChecks](../../specs/ContextPaths.tla) applies to the requested
owner for a local lookup and all owners for verification. A problem
with the test directory alone preserves an established owner for a
source query. Querying the prohibited path itself still fails.
[Verification](command-results.md#verification) combines directory
findings with the inventory, even if no project declares a test.

## Candidate inventory

Gather candidate names across the worktree using the
[discovery scope](../03-requirements/first-version.md#discovery).
Keep three inputs to [`ToInspect`](../../specs/CheckoutInventory.tla).

1. Tracked candidate paths, including paths under ignored directories.
2. Untracked candidate paths remaining after Git's standard exclusions.
3. Every registered Project Path resolved against its owner, even when
   absent from both lists. Check unsupported declarations explicitly.

The first two inputs are independent of registrations. Listing Git
paths from the root with [`git ls-files -z --cached --others --exclude-standard`](https://git-scm.com/docs/git-ls-files)
can supply names. Preserve NUL-delimited paths, including whitespace,
and combine duplicate occurrences of a path without dropping competing
claims. Keep distinct spellings for collision checks.

Inspect the current file at each path through the boundary above.
Use [project inspection](project-inspection.md) to distinguish a project,
a configuration or deployment, and an unresolved file. An index entry
can survive deletion or contain older bytes. An inaccessible ancestor
can prevent observation even when Git skips the directory by design.
If the path resolves to a file and reading its contents fails, the file
is present and unresolved. That read failure alone leaves enumeration
complete.

## Completeness

Return the observed files, classifications, failures and enumeration
status together. A [successful Git exit](../../verification/README.md#checkout-inventory)
alone cannot establish coverage. Failures to list a directory, evidence
of omitted paths, truncated output or an unexamined required path leave
the scan incomplete. Preserve the affected scope. Do not claim coverage
of an omitted subtree.

Pass the status to [`Discovery`](../../specs/CatalogOwnership.tla).
Report observed defects, including unregistered projects, even when
other directories could not be scanned. Only a complete scan can report
that a registered file is missing. A file with unresolved contents
prevents verification from passing even when enumeration finished. See the
[inventory cases](../06-acceptance/first-version.md#checkout-inventory).
