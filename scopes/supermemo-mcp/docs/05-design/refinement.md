# From native observations to output

[PopupWatch](../../specs/PopupWatch.tla) starts with no displayed pair.
One completed `MenuInfoMonitor.monitor` poll maps to `Poll`. Cursor,
window and item inspection are internal until the poll yields its
console output and updated display. Capture the output for that poll,
including silence, before the next sample. A synthetic interrupt on
the next cursor request maps to `Interrupt` and the final stop message.
Output codes 1–3 identify pairs, 4 means waiting and 0 means silence.
The [oracle](../../verification/PopupOracle.tla) emits the input and
output on stop. `ExactDisplay` reconstructs each prefix from the last
observed window, independently of the program's cached string ID.

Inputs 1 and 2 share a window; 1 and 3 share a menu. Input 4 is no
window. Inputs 5–7 are a non-popup window, missing menu and empty
menu. Check all prefixes up to three polls, then interrupt, including
no polls. The bound admits a change in just one handle, a gap and
reappearance, and leaving and reopening the same pair. Weak fairness
of `Next` and the finite input bound force completion. This does not
guarantee a desktop will deliver an interrupt, nor model interruption
mid-print.

[LabelRead](../../specs/LabelRead.tla) abstracts the native call sequence
for a positive length: `Query`, optionally `Measure`, then `Transfer`.
The first two obtain a size, not text. Allocation and pointer conversion
are internal. Count a read only with the writable array still live and
the expected capacity available. Compare the returned text, empty marker
or failure with the [terminal row](../../verification/LabelOracle.tla).
The bounded check assumes a known size after at most two requests,
a stable item and returning calls. Native ABI, UI timing and special
or fallback labels are outside this model. Check these paths separately.

Process selection and bit decoding use fixed-input predicates. The
[consumer checks](../06-acceptance/diagnostics.md) compare the original
row identities and actual rendered item lines, not simulated UI output.
