# Agent status

For [ENG-015](../03-requirements/completion.md#eng-015), use a
[matching tool](execution.md) in a trusted stable Linux checkout:

```sh
mise run --quiet --raw eng -- agent status --base REV
mise run --quiet --raw eng -- agent status --base REV --handoff /private/task
```

Use the agreed comparison commit, not HEAD after committing your work.
Include the complete Git-visible worktree and index, not just the last
commit. Keep the ordinary [planning assumptions](planning.md#requests)
and history. No tests, deployment or second assessment run here.

## Reading the answer

Expect a [command result](command-results.md#process-boundary).
`completion` identifies the base and head, dirtiness, the number of
distinct changed paths, full plan steps, potentially affected requirement IDs,
unknowns and all manual obligations. Inspect [plan](./planning.md#reading-the-answer) for
the full paths and reasons. An index deletion with an untracked file
at the same path has two change records but counts as one path in the
summary. Never narrow the matrix from these hints.

- `idle`: a clean comparison with no new commit or selected handoff.
  No evidence or approval is implied.
- `attention`: inspect the diagnostics and the separate `job` and
  `review` records. Explicitly report gaps if further work is unavailable
  or would exceed authority. A missing observation does not prove a
  check was never run.
- `recorded`: the exact automated pass and a review reference were
  supplied. This says nothing about reviewer identity, undiscovered
  omissions, manual acceptance, permission to merge or other candidates.

Exit 0 for idle or recorded. Exit 1 for attention or unavailable
observations. Preserve failures alongside gaps; gaps take precedence
in `status`. Missing scope cannot give an idle answer.

## Optional handoff

Without `--handoff`, use `ENG_AGENT_HANDOFF` if set. Never search for
the last successful report. The **trusted coordinator**, not an agent
seeking approval, supplies a private absolute directory outside the
checkout (mode 0700), with ordinary single-link files. Require Linux
[statx](https://man7.org/linux/man-pages/man2/statx.2.html) to confirm
file type and link count. Use one directory per task,
keep it stable while inspecting it and replace its selected request
**before** starting a retry. Keep prior artifacts separately. Use
UTF-8 JSON, no duplicate keys. Limit each control file to 64 KiB and
the report to 32 MiB.

1. Before dispatch, write `request.json` with the exact [CI subject](../../../../repo/docs/04-contracts/ci.md#request):
   `{"base":"…","head":"…","candidate":"…","attempt":"…"}`.
   Use full lowercase Git object IDs and a unique attempt. Use the same
   base for status and review. This first version requires the source
   HEAD, the tested two-parent merge object in local Git, its exact
   ordered parents and the same tree as HEAD. A different merge tree
   needs separate inspection, not a branch pass.
2. Keep the unaltered full [CI publication](../../../../repo/docs/05-design/assessment.md#using-the-result)
   as `report.json`. After observing the actual **job** exit and stored
   bytes, independently record `delivery.json`, for example
   `{"exit":0,"sha256":"…"}` with the lowercase SHA-256 of that file,
   including the final newline. Do not derive the expected request or
   exit from the report. Don't update the digest to fit later bytes.
3. After [independent review](../../../../repo/docs/01-governance/repository-checks.md#reviewing-changes-to-checks)
   of the exact change, its previous commitments, this evidence and
   applicable manual work, the coordinator can supply `review.json`:
   `{"base":"…","head":"…","reportSha256":"…","reference":"…","outcome":"reviewed"}`.
   Use a nonempty locator to the real review, not its contents.
   Use `open` for outstanding concerns. Do not report a partial review
   as reviewed. No self-attestation. [Original-input review and confirmation](../../../../repo/docs/03-requirements/original-inputs.md#input-003)
   and human decisions remain separate requirements.

`job.state` distinguishes missing, unavailable, stale and matched
evidence. Only a matched record gives an observation for this comparison:
the selected request, publication hash, observed exit, scope, original
decision, failures, gaps and execution summary. Use the referenced report
for individual native identities and links. `review.state` is unbound
without a match. Otherwise distinguish missing, unavailable, stale, open
and referenced. A damaged review cannot erase a matched failure.

Assume trusted records, toolchain, native observations and storage,
including the coordinator's choice of **current** request and inputs.
The caller checks any change in external dependencies or environment
against that request. The tool observes a publication for that job,
not a successful run in the developer environment. Reassess on any
change; never feed these files into a new verdict. See
[limits](../05-design/completion.md) and [event timing](../../../../repo/docs/04-contracts/agent-feedback.md).
