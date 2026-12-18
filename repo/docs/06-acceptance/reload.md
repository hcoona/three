# Watching a live configuration

## RELOAD-001

Refines [RELOAD-001](../03-requirements/reload.md#reload-001) via [OnChangeDedup](../../../scopes/MicrosoftExtensions.Options.DedupChangeExtensions/src/OptionsDedupChangeExtensions.cs): the [watch](../../../scopes/WebHdfs.Extensions.FileProviders/src/WebHdfsFileProvider.cs) invalidates the monitor, a live open samples the file and the listener sees only changed samples. The [mapping](../05-design/reload.md) distinguishes capture from registration.

TLA+: [Open](../../specs/ConfigReload.tla) → [Refines](../../verification/ReloadOracle.cfg)

Run `mise exec -- uv run --locked pytest repo/tests/test_reload.py` in a
trusted checkout. The [suite](../../tests/test_reload.py) must establish
all of the following, not just a matching final value.

| Configuration | Expected result |
| --- | --- |
| [ConfigReload](../../verification/ConfigReload.cfg) | 32 system states. Each notification prefix is exact, allowing an owed call. The service catches up. |
| [ReloadEdges](../../verification/ReloadEdges.cfg) | 65 allowed edges, including 32 stutters. The observed service history must follow them and be caught up at the polling boundary. |
| [ReloadProtocol](../../verification/ReloadProtocol.cfg) | 498 states. The live composition starts in the system's initial view, refines its steps and settles. |
| [LocalReload](../../verification/LocalReload.cfg) | 1,510 states across live, stale and late strategies. All three preserve the checked local safety, steps and progress obligations. |
| [StaleOpen](../../verification/StaleOpen.cfg) | Using the earlier lookup at open violates the action property `Refines`. |
| [LateWatch](../../verification/LateWatch.cfg) | Capturing the next baseline after reading violates `Converges`. A recovered watcher can stutter with only the first revision sampled. |
| [ReloadOracle](../../verification/ReloadOracle.cfg) | 872 states. Each scheduled step follows the composition. All 48 schedules finish and produce one expected trace each. |

The [observer](../../verification/ReloadOracle.tla) explores a subset
of the interleavings. For each pair of A and B values, place the second
write before the first good poll, after that poll samples, after status
lookup or after opening the live contents. Each placement runs with and
without a failed poll. The first two placements also run with a failed
successor baseline, separately and together with a failed poll.

Build one client from both local NuGet archives. Match **both** loaded
output DLLs to the archive bytes. The client receives only the inputs.
A local HTTP handler holds a captured response until the writer completes
the second update. The next polling request after two successful polls
ends observation, before its response. No sleep selects the interleaving.

Compare the entire ordered trace, including errors, rearming, reads,
unfiltered samples and deduplicated notifications. For B then A with
the second write between lookup and open, both samples are A and the
listener stays silent. Move the same write just after open: expect B then A. See the
[diagnostic procedure](../07-operations/reload.md) and
[limitations](../04-contracts/reload.md). No live service is contacted.
