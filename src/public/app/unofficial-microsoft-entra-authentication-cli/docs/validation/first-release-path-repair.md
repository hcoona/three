# Entra CLI 1.0.0 Qualification PATH Repair

This one-time procedure resolves the isolated .NET SDK side effect recorded in
[Issue #2523](https://github.com/hcoona/three/issues/2523#issuecomment-7797274421).
It applies only to original Official run `49973755321`, attempt 1, and its
existing designated Windows user. It neither qualifies the replacement archive
nor authorizes authentication, a new dispatch, or publication. Before execution
check that the [Delivery Wave](../../../../../../docs/delivery-wave.md#release-entra-cli-100-on-github-and-winget)
and this independently reviewed procedure are accepted on `main`.

## Target and preflight

The only permitted write is to that user's `HKCU\Environment` value `Path`.
The target is the **full literal** path to `.dotnet\tools` under the
`DOTNET_CLI_HOME` set by this attempt's local validator build. Derive it from
the recorded owned scratch root and reviewed local worker source, not a suffix
search, the current process PATH, or an assumed temp directory. Confirm the
scratch home and current Windows user using local records without exporting
private paths or identities. Stop if ownership, exact target, or authorized
session cannot be established.

The operator keeps other software that may write the user PATH stopped for
this short repair. Do not repair while a tool install, Windows Settings edit,
or other PATH writer is active. The registry value does not offer a portable
compare-and-swap here; rereading immediately before the single write detects
preexisting drift, but does not replace the operator's quiescent window. If
that window cannot be established or concurrent modification is suspected,
stop. Do not terminate an unrelated process to obtain it.

Read the registry using `RegistryKey.GetValue` with
`RegistryValueOptions.DoNotExpandEnvironmentNames` and record the
`GetValueKind` result in process memory. Accept only `String` or `ExpandString`
with non-null string data. Split on literal semicolons with empty segments
preserved. Require exactly one ordinal match to the full target, with no
normalized second match that could create uncertainty. Do not normalize the
retained string, expand environment variables, trim fields, or compare
against machine PATH. Remove only the matching segment and join the retained
segments in the original order.

## Single write and verification

Use one non-elevated native PowerShell process under the owner-designated user.
Keep the original value and derived expected value in memory; do not print
or save them. Before opening the write boundary, retain a sanitized start
record in the existing qualification scratch and ensure no prior repair write
has been attempted. Keep the start record even if interrupted after it is
written. If history or ownership is uncertain, do not repeat.

1. Immediately before writing, reread the unexpanded text and value kind;
   require ordinal equality with the original snapshot and the same kind.
2. Call `RegistryKey.SetValue` once for `Path` with the expected string and the
   exact original kind. Do not use a process PATH setter, broadcast an
   environment change, or make another registry write.
3. Reopen the key read-only and compare the unexpanded readback ordinally to
   the expected string; check its original kind and confirm the target is
   absent. Exact string equality establishes that every other segment's text,
   order and empty fields were preserved. Do not claim to update inherited
   PATH in already-running processes.
4. If the readback mismatches, the write throws, or outcome is uncertain, stop
   and retain only the categorized failure and whether the write was attempted.
   Do not attempt a second write or restore the snapshot over a possible
   concurrent change; record the issue for the owner's decision.

Retain only a sanitized outcome with run/attempt, procedure revision, target
ownership confirmed or uncertain, counts before/after, write attempted or not,
readback booleans for target absence, value kind preservation and exact remaining
text/order, and any fixed stop category. Do not retain or publish PATH values,
private paths, or Windows identities. The result is repair evidence only. No
machine PATH, system/security policy, account, consent, or shared WAM state is
changed. Future isolated SDK operations must disable automatic user PATH
registration with `DOTNET_ADD_GLOBAL_TOOLS_TO_PATH=false` before starting.
