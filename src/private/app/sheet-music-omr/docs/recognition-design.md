# Reading staff notation for an editable score

The task is to read printed staff notation. Our first end-to-end use case is
piano music: the pianist wants an editable copy of **this edition**, not the
most likely performance of the piece. Which intervention leaves less music
to find, check and repair without hiding new mistakes? Eliminating
discrepancies in an intermediate file is not the goal.

This is design guidance for contributors choosing a comparison under
[#686](https://github.com/hcoona/three/issues/686), not a new scorer, release
gate or grant. The [project portal](../README.md#records-and-authority) routes
to the controlling requirements and protocols. In particular, the
[W9 protocol](training-protocol.md#w9-recognition-and-model-evaluation-protocol)
selects readers; a preference in this design cannot promote one.

## Improve recognition before optimizing review

Prioritize better transcriptions through [data preparation and fine-tuning](https://github.com/hcoona/three/issues/2283).
Start with [eligible structured music](#choose-sources-by-the-question).
Before a [matched training comparison](training-protocol.md#w9c-matched-data-comparisons),
verify the labels against what the model sees, check which targets actually
contribute to training and ensure enough independent works for evaluation.
For example, to test scan augmentation, change the image treatment, not
the music, labels or training budget. Check whether gains transfer to real
pages before drawing conclusions about the intended use.

[Score the frozen first reading](#account-for-what-changed) (`P0`), not the
working edition. The pianist can start editing without waiting for evaluation.
Suppose the first reading omits a chord tone and a fingering in the same
aligned bar, both scored at L1. Restoring just the tone improves chord
membership and can reduce edit distance, even though the bar still fails
the zero-error check. Offering a correct second reading instead improves
candidate coverage but not the first reading. Track these changes
alongside failures and regressions, not in a new weighted score.

The pianist has to check every detail when mistakes could be anywhere.
That explains why recognition quality matters. Human proofreading of the
finished draft comes last. Defer optimizing the review interface and alert
ranking, not training-label verification or the existing evaluation and
safety checks.

## Start with two different jobs

- **I have pages.** Produce a first transcription, show what is missing or
  ambiguous, and let me correct and export an edition. Compare with making
  the same edition by the existing workflow, including obtaining its draft.
- **I also have a draft.** Find the mistakes worth my attention in that
  fixed draft. The other reader should read the page independently before
  seeing the draft. A reader can notice an error without knowing the right
  answer, and can share the draft's error without flagging it.

Keep both paths. Do not make an existing draft a prerequisite for reading a
new page, or replace a useful draft wholesale just because a new reader can
parse every piece. Choosing which path to use depends on draft availability,
quality and cost. A benchmark with a supplied draft does not measure the cost
of making it.

For later workflow comparisons, use the
[correction-session measure](training-protocol.md#shared-comparison-procedure):
**active minutes per 100 written measures**, alongside unfinished work and
residual errors, especially wrong readings released without review. In a
separately sampled session, count the passage on paper, not just the bars a
recognizer returned. Count time to locate and check, edit and verify once,
including time spent checking passages that prompted no alert or edit.
Report preparation (including any draft acquisition), reviewer, task,
unresolved items and machine wait separately. A quick session that abandons
a page is not a win. Match passage difficulty and avoid timing the same
reviewer on a passage they have just learned. Do not turn symbol counts, flag
budgets or the [review-pass projection](evaluation-protocol.md#statistical-estimators-review-pass-model-and-gates)
into observed minutes.

## What the inverse problem permits

Use the existing [paper, reading and meaning model](models/README.md), not a
new universal score representation. Let `I` be the printed edition including
system extents, `X` the cues that survive capture, cropping and processing,
`T` a report and `M` the editable meaning. A latent source file or imagined
performance is not `I`. Ask which **observable decision** is at stake: an
onset, an accidental, the member of a chord, a span endpoint or a complete
reading.

For fixed evidence and incoming state, consider the supported readings that
account for those cues. Project them onto the decision before asking whether
an answer exists and is unique. This is a specification device, not a claim
that a beam enumerates that set.

1. **No consistent reading.** Check input coverage and state, unsupported
   content and instrument failure. Exhausting a search budget is not proof
   that the paper is inconsistent.
2. **One observable answer.** Follow the [transcription rules](text-format.md#transcription-rules)
   and write the canonical reading. Multiple spellings need not be multiple
   answers. A single model suggestion is not proof of uniqueness.
3. **More than one.** Preserve the uncertainty at the affected scope. Ask for
   more visual context or use the [review mechanism](text-format.md#review-markers);
   do not let musical plausibility manufacture a printed fact.

If two sources yield the same `X` but require different decisions, no function
of `X` alone can always recover the source choice. Distinguish a missing cue
(reobserve), a notation convention (canonicalize), a renderer that printed
something different (hold the pair), and a genuinely underdetermined reading
(ask). Another renderer supplies a controlled comparison, not a vote on what
was printed in the input image.

### Counterexamples to keep near the design

These are reasoning examples, not prevalence estimates. Each changes what we
would build or measure.

- A shared head with one finger number may represent one physical strike.
  If hand and strike are confirmed, describe the action once. Keep both
  voices, their durations and relations; the [lower voice number convention](text-format.md#marks-and-words)
  is a transcription choice, not a hand detector. Now add a lower octave:
  two offered readings can attach the number to the same high key and **both**
  miss the low key suggested by the page. Offer “neither” as well as “unclear”.
- A natural sign can be redundant for sound but visible for transcription.
  Conversely a missing key change can alter later sounding notes even if
  their written tokens are unchanged. Keep written observations, effective
  state and sounding consequences distinct. A legal join is not a reading
  certificate.
- An adjacent second can stagger both heads and digits. Sorting a whole stack
  by height can swap two fingers. A printed `3` may coexist with a triplet;
  rhythm can rule out a reading without proving the surviving one. See the
  [decision audit](models/printed-decisions.md) and [reading rehearsal](models/reading-rehearsal.md).
- Sorting two drawn finger numbers can change their order but not their span.
  Conversely, always assigning an octave the same pair makes that pair
  predictable without reading it. Holding the digit histogram fixed does
  not hold the distribution **given the music** fixed. Preserve uncommon
  but legible readings and use changed-mark controls before attributing a
  result to vision.

## Choose the reference for the image

**Decision:** Prefer re-engraving eligible structured editions of real music
over inventing the music or transcribing an image first. Choose sources by
the notation to be read, not by a piano label, a particular website or a
single file format. Start with public-domain or permissively licensed
editions. Real works supply musical context, voicing and editorial choices.
The frozen variant supplies the intended answer **for its own rendering**,
not for another edition.

Use these pairs as the primary source for building training data and
testing recognition mechanisms with known answers. Use real images to
test transfer. These are different questions, not a target data ratio.

For example, suppose a transcription omits a printed fingering:

| Image being read                                                    | What follows from the omission?                                                                                                |
| ------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| Original scan with the digit                                        | Check the transcription against the page. A reader reporting the digit may be right.                                           |
| New engraving of the transcription, intentionally without the digit | The absence can be a correct target for this new image, even if the file is a poor copy of the original.                       |
| A version that includes the digit, but the renderer or crop lost it | Hold the affected pair. Do not erase the label or score the missing evidence as a recognition failure in a known-answer study. |

The last two crops can look identical. The [paper model](models/README.md#layer-0-what-can-a-reading-establish-about-the-paper)
explains why checking only the output or a symbolic round trip cannot tell
them apart. A wrong note can likewise be the right transcription of a new
print. That does not make a corrupt file usable, a contrived variant
representative or a generated label automatically trustworthy.

Scale this by checking the **generation process**, not by transcribing each
output again. Preserve symbol identities through drawing and transformation,
exercise the checks with deliberately broken pairs and inspect a frozen
sample. Keep uncertain pairs out and fix recurring failures at their source.
For example, can the [paired generator](../README.md#prepare-paired-synthetic-systems)
show that changing a finger number changes the printed digit at the right
note and that the cue survives scanning? Whether a pianist would choose that
finger is a separate question about the distribution of examples. A native
digit is not a prerequisite for teaching the printed shape of an injected one.
Neither origin waives [image qualification](synthetic-protocol.md#qualify-the-actual-image-and-target-together).

### Test on new music without giving up known answers

**Design proposal for [#2283](https://github.com/hcoona/three/issues/2283),
not a run protocol.** Does practicing second-voice entries, exits and
reattacks help a pianist get a complete first transcription of other
works without a draft? Keep synthetic pages on both sides: start with
notation, then engrave it. The score tells us what to check. It does not
tell us whether the mark survived or the reader has seen the music before.

**Separate the work from the image.** Re-engraving an eligible existing
work is still the preferred way to get musical context with a known
answer. If prior use cannot be established, changing the font, key or
random seed cannot make that work unseen. A separate study could instead
test one designated engraving per independently created new two-staff
piano work. Its result would concern those editions, not existing
repertoire, photographs or scans.

1. **Specify the contrast before fitting.** Compare ordinary practice with
   replacing a fixed share of the same source passages with
   [second-voice exercises](#test-where-a-second-voice-enters-and-leaves).
   Match starting weights, work exposure, rendering policy, update budget,
   seeds, checkpoint rule and decoding. The notation and targets change:
   check each arm's actual pixels, prompts, target tokens, masks and loss
   contribution. Report exposure and token differences. This tests a
   practice mix, not a single voice pattern or a
   [same-target scan comparison](training-protocol.md#shared-comparison-procedure).
2. **Keep confirmation separate.** Before development, specify musical
   coverage, grouping, exclusions and sampling. After locking both readers,
   a separate team could compose complete works or generate them from
   independently specified rules, without seeing development examples
   or outputs. Keep the pieces, private rules and seeds out of fitting,
   monitoring and selection. An independent custodian would verify
   rights, creation and access history, screen arrangements,
   transpositions, reused templates and near duplicates, and seal the
   roster, exclusions, pages and answers. Count related versions together.
   A creation date cannot establish musical independence. Unresolved
   overlap blocks an unseen-work claim; do not reset prior assignments.
3. **Check for shortcuts.** Even different generators could always add the
   second voice in bar three. A reader could then guess from position.
   Include separate controls where the same passage at the same position
   appears with and without the line. Check each print against its own
   frozen variant, including actual breaks, both tie ends and final input.
   Present variants separately without feedback. Keep controls with their
   parent work, outside the primary count. Before sealing the panel, hold
   any pair whose engraving omits a required mark. A reference defect
   discovered after sealing stops the affected inference; do not shrink
   the denominator, replace a work or change the answer. If a blind reader
   drops a clearly printed system from a qualified page, retain the failed
   reading. Supplying the missing crop can diagnose it, not erase it.
4. **Compare the first readings.** Give both readers the same complete
   pages, no draft, reference boxes or reference carry. Freeze outputs,
   choices and failures before revealing the answers. Compare the share
   of works transcribed completely and correctly, weighting each work once.
   Require valid assembly, no missing or extra material, no unresolved
   slots and agreement on all prespecified content. An abstention cannot
   pass; an arm that never ran has no score. Keep the
   [bar-level comparison](#account-for-what-changed) alongside this result.
   Locate new and repaired mistakes separately at genuine repeats, tied
   notes, chord members, the other staff and cross-system endpoints.
   Missing evidence cannot establish safety.

Before fitting, set the smallest useful gain and each harm limit,
including the unit, denominator and treatment of unknowns. Suppose the
control reads 10 of 100 genuine reattacks correctly and the new reader
loses two of those. The loss among previously correct reattacks is
`2/10`, not `2/100`. Identify those opportunities from the control and
reference after reveal, never from the new reader's output. No
opportunities means no rate.

Use separate development works to plan independent support and paired
uncertainty, allowing for related authors or templates. Report sensitivity
to removing each work. To support the claim, the lower bound on gain
would have to reach the target and the upper bounds on harm stay within
their limits under the planned joint analysis. Insufficient support or
inconclusive bounds leave the question open.

This proposal admits no sources and changes no gates. New music and this
training contrast would need their own [scope and evaluation rules](#check-the-proposed-comparison)
before use. They do not replace W9c qualification or real-page evaluation.

### Vary marks within an edition

**Decision:** Mix marked and unmarked notes in the same system. Keep the
extremes as controls, not the whole distribution. Vary how heavily an
edition is annotated, where marks cluster and which individual notes carry
them. For example, leave one staff bare, mark a short run on the other,
then repeat the phrase with just a few finger numbers. Otherwise a reader
could learn the editor's general habit instead of checking each note.

On four successive notes, compare `1 2 · ·` with `1 · 2 ·` (a dot means
no digit). Same count, same digits, different answer. Keep other markings
fixed. Check omissions and additions separately from wrong values, wrong
attachments and changes outside the edited passage. Confirm actual breaks
and ink: moving a number can also change spacing or the scan. For a
partial stack, follow the [printed side and head order](text-format.md#marks-and-words);
do not hide a choice of inner note in the source.

Use [local variants](../README.md#vary-fingering-coverage) for these questions.
Count intact editions, matched changes and complete sets separately.
If only the version with the moved digit is clipped, exclude that comparison.
The original version can still be checked on its own. No variant adds an
independent work. A distribution change is not a scan-only comparison
or evidence of better recognition.

### Compare single edits on the same music

**Decision:** Alongside balanced sampling, test related versions in which
one written feature changes and the musical context stays fixed. A reader
can learn a shortcut even when every symbol occurs equally often. For
example, if a particular passage at 96 always shows a quarter note in its
metronome mark, the passage and number together predict the beat unit.

Compare the [same passage and printed number](../README.md#vary-the-metronome-beat)
with a half, quarter or eighth beat. Keep a version with no mark. Changing
the beat changes the playing speed, not the written staff notes. Check
the unit, number and attachment separately. Count how often the reader
gets the **whole set** right in one view, not just how often it reads
each unit across unrelated tunes. Offering all three alternatives can
cover the answer without ranking it first.

Apply the same question to a chord: keep the outer notes and duration,
omit the middle member or print it at either of two heights. Counting
three heads cannot distinguish the two triads. Check for changes to
other notes and later pitches too. Verify each version's actual ink and
breaks; do not assume only a few pixels changed.

When comparing training distributions, match the music, exposure budget
and starting weights. Check what else changed, such as the range of
numbers per tune, repeated images and the order of examples. Judge the
frozen first reading on other works. These are comparisons to try, not
default sampling proportions or a change to [qualification](training-protocol.md#w9c-matched-data-comparisons).

### Test where a second voice enters and leaves

**Decision:** Vary the neighboring bars, not just the number of voices at
one point. Keep the moving upper line on a staff. Add a lower half note
in the middle of three bars of 2/4. Compare that print with versions
where the lower note is also struck in the preceding bar, the following
bar or both. Include a change of pitch, a version with no lower part and
a genuine repeat without a tie. A [missing line](text-format.md#voice-lines-and-durations)
is not a printed rest.

Reading the middle bar correctly can hide an early entry or a late exit.
Deleting repeated notes can fix an extra copy but erase a real attack.
On the first reading, distinguish added, missing and changed notes in
each bar. Check the whole passage too: moving an entry one bar earlier
can preserve the total number of notes. Separately, test whether the
upper note of a shared-stem octave survives. Losing it is not evidence
that the reader missed a second voice.

**Which repeat did the revision lose?** In a
[two-bar exercise](../tests/test_voice_ownership.py), give the treble a
second voice in bar one and write four separate bass eighths, G G A A, in
bar two. The old reading omits the voice and ties the Gs. Two revisions
restore the voice. One leaves the wrong tie alone. The other fixes the Gs
but ties the As. Both gain a clean bar. Even the per-bar L1 difference
counts, reference element counts and matching element counts agree between
the revisions. Only the second revision loses the previously correct
second A attack.

Compare at each matched note, not just within each bar. Keep lost and
restored attacks separate. Reverse the example by tying both pairs in the
reference: a revision can also introduce a new attack where a note should
continue. Check [both ends of the tie](../README.md#check-who-plays-a-note)
and keep missing or ambiguous heads separate from either decision.

**Challenge the shortcut, not just the error.** A reader could count heads
at the start of each bar and still pass every version of a single-note
exercise. Try the [four-bar controls](../README.md#vary-a-second-voice).
Keep both pitches and durations, but put the heads on one stem instead of
two. Now a reader looking only for a down-stem could pass. Keep the two
stem directions and write two successive quarters on one line. This last
contrast also changes timing. Check both the grouping and the actual notes:
knowing that two voices occur somewhere in a bar cannot locate their attacks.

Even the exact times when two voices attack together can miss a mistake.
On beat one, print two quarters on opposite stems. On beat two, give one
line D and the other a rest. Exchange them. Pitch, timing and simultaneous
attacks agree, but [the owner of D](../README.md#check-who-plays-a-note)
has changed. Check the rest and stems too. Then try a half-note D and a
second D starting a beat later. Both end at the barline. Knowing that the
next D continues does not tell us which note started the tie. Check both
ends, including the ink at the start of the next system. Hold the pair if
the incoming stroke cannot be distinguished from a neighboring head.

For a [matched practice question](models/README.md#voice-windows-what-can-a-shortcut-predict),
compare two versions per phrase with the same number of two-voice bars
in each version and the same totals at each position. For diagnosis keep
all versions: if only two bars out of four can have a second line, reading
three tells the reader the fourth. Check both sides of each single edit
in one view, the whole path, and what changed outside it. Report answers
recovered after abstention separately from corrections where both readers
returned a complete first reading. Test on other music.

**What else changes when a voice comes and goes?** Write `1` for a bar
with the lower line and `0` for a bar without it. The pairs `1100/0011`
and `1010/0101` both put the line in each position once. But alternating
removes **every** `11` boundary. There is nowhere left to contrast two
strikes of the same lower note with a tie across the barline.

Even matching the two-bar patterns at each boundary leaves a choice.
Compare these two self-authored pairs, reading each row left to right:

| Pair | Version 1 | Version 2 | Bars 3–5 across the pair |
| ---- | --------- | --------- | ------------------------ |
| A    | `1011011` | `1101101` | `110`, `011`             |
| B    | `1011101` | `1101011` | `111`, `010`             |

Each version has five ones, two internal entries, two internal exits
and two `11` boundaries. Swap the tails of A after bar four to get B.
Both versions have a `1` at bar four, so the swap preserves the counts
at every boundary. Yet B adds both an isolated lower note and a run of
three bars with the lower line.

This trade-off is unavoidable at any interior bar. Count versions with
a `1` there. Subtract those with `11` on the left and those with `11` on
the right. Add back `111` because it was subtracted twice. The result
counts `010`. With the position and boundary counts fixed, each extra
`010` therefore comes with an extra `111` at the same position. A change
in recognition would not isolate the effect of practicing `010` alone.
And `111` can mean three separate attacks, not one sustained sound.

A structural edit can change spacing and the [scan key](../src/sheet_music_omr/synthetic/degrade.py).
Check the actual breaks and the rest of each image before attributing a
change to local ink. Do not alter the registered scan, count shared editions
twice or infer visual attention from a passing panel. These controls do not
prescribe a training mix or change the evaluation rules.

### Choose sources by the question

Separate three questions:

1. **Can the example teach this notation?** A violin part and a piano staff
   can show the same beamed eighth notes. Changing a catalog tag or moving
   the file to another archive does not change where the heads lie or which
   notes the beam joins. A single staff cannot demonstrate a beam crossing
   to the other staff. For a pitch question, specify written or sounding
   pitch and check the required clef, key, accidentals and transposition.
2. **Can we represent the answer?** A verified single staff could support
   a separate staff-level task. It is not a complete
   [Text Score 2](text-format.md) piano system. Do not invent a lower staff,
   silently drop parts or treat unlabelled marks as absent. An extracted
   part, verified after re-engraving, can label its new image, not the
   original ensemble page.
3. **Does it help the intended reader?** Test shared skills separately from
   complete systems. Compare adding diverse notation with a matched control
   at the same training budget. Check for gains and regressions on independent
   target pages, including dense chords, voices, cross-staff relations and
   pedal marks. A gain on isolated notes does not establish better drafts
   or less correction work.

When choosing the next corpus, compare alternatives before investing in
another recovery rule for the current one. Count distinct works that add
needed notation, not files or renders. Compare the cost of verifying rights,
recovering full notation and checking the actual images. Examples to assess,
not a list of approved inputs:

- [Mutopia](https://github.com/MutopiaProject/MutopiaProject/blob/f0ea248460277d69abe497f962c492d35886b1d4/README.md#L1-L9)
  provides LilyPond sources. Check the [license of each edition](https://www.mutopiaproject.org/legal.html).
  Compare a supplied engraving with a verified source rendering; do not
  assume a different typesetter, version or line break preserves the pair.
- [OpenScore Lieder](comparison-protocol.md#openscore-lieder-sample) illustrates
  the distinction between a song and a newly engraved accompaniment extract.
  [OpenScore String Quartets](https://github.com/OpenScore/StringQuartets/blob/2614b0b2958dd1ce3f52e172a43e5f4d0e29570f/README.md#L8-L15)
  offers another MuseScore source with a [CC0 statement](https://github.com/OpenScore/StringQuartets/blob/2614b0b2958dd1ce3f52e172a43e5f4d0e29570f/README.md#L91-L94).
  It could supply part-reading examples without being piano repertoire.
- [PDMX](synthetic-protocol.md#w4a-symbolic-source-intake-rights-partitioning-and-test-exclusion)
  offers a MusicXML route. Its existing filters apply to that intake, not
  to the definition of staff notation.

### Check the proposed comparison

- **Musical coverage.** A public catalog is a place to look, not a license
  for every file. Check the edition, rights, provenance, exclusions and
  [work grouping](synthetic-protocol.md#identify-works-before-generating-variants)
  before use. Keep related sources, arrangements, corrections, transpositions,
  layouts and scans together. Do not turn another view into a new work or
  move a held-out work into fitting by re-engraving it.
- **Mechanism.** Preserve native markings. For a missing contrast, change
  one decision in a real phrase and keep its unchanged counterpart. Use
  self-authored examples for isolated boundaries. Check both directions
  and neighboring material: a reader can follow the changed note while
  losing another. Separate content changes from engraving and scan effects.
- **Image fidelity.** Freeze the exact score after any deliberate edits and
  derive targets at the actual breaks with their incoming state. Check
  [the image and target together](synthetic-protocol.md#qualify-the-actual-image-and-target-together),
  including attachment, cropping, degradation and the reader's final input.
  Do not label from a prediction or a renderer's altered export. Keep
  failures and unknowns visible; distinguish them from valid hard examples.
- **Transfer.** Use authorized real pages to check what carries over to
  capture conditions and actual correction work. Report coverage, ambiguity
  and human effort separately. Synthetic agreement is not evidence of a
  particular degree of realism, real accuracy or time saved.

**Current boundary.** The [complete-system target](requirements.md#omr-req-001-recognition-target)
and [synthetic intake](requirements.md#omr-req-021-rights-segregated-symbolic-intake-and-test-exclusion)
still require two-staff piano music. The [W9c Wave](../../../../../docs/delivery-wave.md#improve-draft-free-piano-transcription-with-synthetic-training)
and [source rules](synthetic-protocol.md#identify-works-before-generating-variants)
limit fresh intake to staged PDMX and reserve eligible local Mutopia editions
for layout checks outside fitting and selection. Do not run LilyPond input,
fetch another collection, reuse private sources or open `TEST` on the
strength of this design. A new source or task needs its own applicable
scope, representation and evaluation rules in place before use. Keep the
[matched comparisons](training-protocol.md#w9c-matched-data-comparisons)
unchanged; adding a corpus is not a scan-only experiment.

### Resolve a real-page disagreement

Keep the frozen score as the **comparison baseline**, not an infallible
reading. Report disagreement under its masks separately from adjudicated
reader errors. For a case already authorized for inspection, check prior
decisions, edition and measure mapping. Read the page and surrounding music
before comparing with the disputed answer where possible; disclose prior
exposure. Distinguish lost input, notation conventions, ambiguous print,
reference defects and reader mistakes. Agreement between models cannot
decide what was on paper.

Propose supported fixes in the [separate versioned review queue](training-protocol.md#w9c-matched-data-comparisons).
Keep the original, evidence, proposed change and its effects on the whole
edition. Ask the pianist only about the unresolved musical choice, with
enough local context and an “unclear” option. Record whether the answer
came from visible ink or contextual judgment. Preserve frozen labels,
masks, splits and scores. A dispute is not permission to open a sealed case.

## Proposed division of work

Keep one blind system reader and the existing symbolic toolchain as the
reference architecture. Specialize only where a paired comparison identifies
lost value. These are responsibilities within the application, not a list of
new services or an assertion that workflow integration has shipped.

| Boundary                  | Responsibility                                                                                                                                                           | Failure that survives a local success                                                                            |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------- |
| Page to evidence          | Preserve the page, system order, crop transform and actual model input. Check completeness separately from readability.                                                  | A precisely detected staff can still lose a direction at its edge. An absent system has no tokens to validate.   |
| Evidence to first reading | Use Text Score 2, explicit context and bounded decoding. Retain gaps, provenance, alternatives and reasons.                                                              | A fluent legal reading can have the wrong key. Resuming after a gap restores local work, not the missing prefix. |
| Reading to notation       | Resolve meter, clefs, key, accidental scope, split bars and typed spans. Keep optional layout hints separate from content.                                               | A valid local edit can reconnect the wrong voice or change a remote ending.                                      |
| Notation to review        | Show the source region, relevant context and the effect of a choice on keys, timing or editing. Keep judgment and subsequent corrections separate from initial evidence. | A plausible default can suppress a real question. A flag need not identify the repair.                           |
| Review to interchange     | Rebind the working edition, reassemble the whole score and check supported MusicXML interchange. Surface unresolved or unsupported content.                              | Playback parity cannot certify written signs. A round trip cannot recover clipped ink.                           |

For example, zooming a misread key requires the preceding context and what
follows the sign. Enlarging pixels from an already clipped crop cannot restore
it. Prefer re-observation from the page when available. A new automated pass
is a separately identified candidate; a user's edit belongs to a working
edition. Neither rewrites the baseline.

[FirstReading and WorkingEdition](../src/sheet_music_omr/edition.py) separate
`P0` from later edits. `P0` has no draft, gold or review budget as inputs.
An abstention, a review marker and a dependency on an unresolved prefix are
mandatory work, not optional suggestions. A local resume is provisional.
After an answer, recompute downstream state and validate the **whole**
edition, not just the changed bar or until the headers next match. A failed
revision cannot make the original correct. Keep unsupported cases explicit;
see [whole-edition rebinding](requirements.md#omr-req-032-segment-decoding-whole-edition-rebinding-and-lease-recovery).

The [evaluation observer](models/README.md#independent-clients-of-the-first-reading)
can be absent. When present, freeze the first report, evaluate the independent
comparison with draft `D`, then freeze optional flags before revealing reference
`G` and its masks. Editing does not wait for evaluation. Do not feed a gold
anchor, an oracle crop, a later human answer or a post-reveal ceiling back
into a blind decision.

## Account for what changed

Keep these views side by side, never as a single weighted score:

- **Drafter.** On the same reference ordinals, record wrong to correct,
  correct to wrong, both wrong and both correct. Net gain is the first count
  minus the second. Repeat on the full and converged-aspect scopes using
  their own masks. Keep failed and unaligned units in the applicable
  denominator. An aligned-only rate can improve by dropping a hard bar.
- **Where to intervene.** Track coverage, failed decode, unresolved slots,
  alignment and content separately. For a disjoint account, first isolate
  unaligned rows; on aligned rows distinguish an active core error, other
  active errors only and no active errors. Retain all category tags as well.
  An intervention that fixes one category alone can only turn a bar clean if
  no other active error remains, assuming fixed mapping and no spillover.
  Re-evaluate neighbors and downstream dependencies to test that assumption.
- **Second reader.** Charge flags to draft addresses. Only after reveal count
  distinct wrong reference measures reached through the [catch mapping](evaluation-protocol.md#arm-s0-b-stock-copista-28m-drafter-and-blind-second-reader-modes).
  At each fixed budget report retained, gained, displaced and missed by both,
  plus the attainable count under those same fold budgets. A catch is not a
  correction. A changed flag need not change any catch.
- **Triage and editing.** Track mandatory work on the prediction and optional
  flags on the draft separately. Record newly unmarked wrong readings and
  unresolved mappings, not just fewer markers. Report any overlap on a
  common verified mapping before estimating combined work. If it cannot be
  mapped, report it as unknown, not free. Never add counts of systems,
  markers, draft flags and reference errors.

For a **supplementary** question with a supported answer, freeze the actual
ordered options (at most three), decision scope and need for review before
consulting the reference. Count a correct committed answer, a correct option
under review, or a miss. Record first correct rank, confident misses and
abstentions (misses) separately. Missing reference support is unavailable.
A marker's auxiliary text is not necessarily a complete bar. Score each
whole option at its declared scope, not a splice, hidden beam or union across
views. A single suggestion can still need review. Grouping identical actions
for display must not change ranks, erase a choice or clear review. None of
this replaces the [W2 layers](evaluation-protocol.md#normalization-and-mask-layers).

## Read the history as decisions, not a leaderboard

The following is arithmetic on recorded **development** summaries, not a new
run or an assertion about unseen scores. See the [project results](../README.md),
[settled runs](agent-handoff.md#settled-baselines-closed-campaign-ledgers-and-future-wave-handoff)
and [W9 baseline and reporting definitions](training-protocol.md#w9-recognition-and-model-evaluation-protocol).

| Observation                                                                                                                                | Decision it supports                                                                             | What it does not identify                                                                         |
| ------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------- |
| W5 recorded 318 of 323 exact two-staff matches and four ink-clipped matches.                                                               | Keep a detector baseline, but test mark containment at the consumer.                             | Number of later reading errors caused by cropping.                                                |
| W7 carried the reader past gaps. W8 `formal-5` counted 263 valid systems out of 318: 107 clean and 156 salvaged, with 286 marked measures. | Keep resumption and explicit holes. Separate clean reads, recovered material and mandatory work. | 263 systems ready to deliver, or 286 additional errors to add to the reference count.             |
| W8 had 476 zero-error L1 measures out of 1,601. Of 1,043 aligned, 723 passed the eight-core diagnostic.                                    | Examine the 558 without a match separately from the 320 aligned but not core-clean.              | Neither is a single root cause. Do not allocate the difference between 723 and 476 to fingerings. |
| On converged aspects W8 had 326/882 zero-error measures. The fixed initial draft had 178/882 errors, hence 704/882 zero-error measures.    | Where a draft exists, test assistance before wholesale replacement.                              | Which measures differ, time saved, or the cost of obtaining that draft.                           |
| W8 caught 65 of those 178 errors at the 20% budget, leaving 113 uncaught. The earlier per-system W6 Copista comparison reported 94/178.    | Reconcile the budgets and mappings before selecting a second reader.                             | A 29-catch gain at matched conditions.                                                            |

Even on the same 882 measures, the two zero-error counts alone permit
anything from 0 to 178 cases where W8 is right and the draft wrong. If
there are `x` such cases, the reverse occurs `378 + x` times. Measure the
overlap: a reader who is a poor replacement can still be useful for checking
a draft. Even that overlap is not the count of errors flagged.

For the last row, [Slice A](../src/sheet_music_omr/training/copista_per_system.py)
ranks the pooled draft (320 flags). [W8](../src/sheet_music_omr/training/w8_runner.py)
ranks within folds (319 at 20%). The difference is not necessarily one
address. Suppose two folds each have five draft bars, each with a one-to-one
match. Number the bars within each fold by descending priority. If the two
highest scores are in fold A, pooling selects A1 and A2; per-fold selection
takes A1 and B1. With errors at A2 and B3 the catch count falls from one to
zero. With errors at A1 and B1 it rises from one to two. Same pooled result,
same two slots, opposite conclusions. Replaying only the aggregate cannot
settle the choice. The [historical GO reference](evaluation-protocol.md#statistical-estimators-review-pass-model-and-gates)
of half the errors would mean 89 catches here, a net 24 more **if attainable**;
it is not the W9 pilot rule.

Even two pooled flag sets without the order can be insufficient. Swapping
two addresses **inside** the same pooled band changes neither set, but
can cross a fold cutoff. The Slice A report writer records recall, not the
full blind order. Do not reconstruct a ranking from that summary. Use
authenticated fold freezes or reproducible blind inputs. Also separate
gains caused by coverage or fallback from improved recognition. For
example, the [Slice A ranking](../src/sheet_music_omr/training/copista_per_system.py)
assigns all bars in a piece equal risk if a crop fails. The
[tie-break](../src/sheet_music_omr/evaluation/stats.py) can then catch an
early error without recognizing it. This mechanism does not say how often
that happened.

## How to choose the next experiment

For each comparison, record this short decision in its existing work carrier.
For [original piano practice](training-protocol.md#train-on-matched-piano-practice),
use the private run record for the design, results and negative findings.
Keep public discussion to method and authorization. Do not start a second
progress log.

Before repeating a comparison, link the earlier attempt and say what changed
or which claim needs independent replication. A stopped preflight is not a
negative learning result. For example, a planned second arm with no updates
and no readings has no score, not a score of zero. Preserve the first failed
check and distinguish planned inputs from actual exposures and skips in
private run records. State what can be rebuilt: verifying input hashes is
not replaying inference, resuming an optimizer or retraining from scratch.

1. **Decision and failure.** Name the user, task and concrete failure. Which
   action changes if the hypothesis is true? What would disprove it?
2. **Opportunity.** Count distinct affected units on fixed support, including
   joint errors, mandatory work and affected pieces. Estimate frequency and
   effort separately. If unknown, sample before extrapolating. Check the exit
   condition first: could even a perfect result change the decision?
3. **Contrast.** Fix inputs, baseline, supervision, one intervention,
   denominators, safety checks, failure accounting and stop condition before
   running. Distinguish a cheap mechanism check from a test of transfer.
4. **Decision after observation.** Report gains and harms, uncertainty by
   piece and sensitivity to the largest contributor. Keep, revise or stop;
   name the evidence that would reopen a stopped branch. Record a new
   surprise as a separate hypothesis unless it invalidates this comparison.

Triage by consequence, not the length of the defect list. A leak, invalid
binding or unsafe silent change blocks the affected use. A frequent, costly
failure with a credible remedy gets a paired test. An unmeasured mechanism
gets a small falsifier. Keep an isolated edge case as a regression witness;
do not turn it into a workstream without user impact. Execution efficiency
matters for feasibility but does not compensate for worse transcription.

### Applying the decision to the existing tracks

- **First, check the measurement.** Can the same draft and frozen flags be
  compared at both fold budgets? Check the catch accounting below on invented
  alignments first. Before any real comparison, follow the W9 baseline replay
  in both original and compatibility paths, including exact flag sets,
  reader-specific calibration and all eight G2 supports. Stop on mismatch.
- **Draft assistance (#1499, #2282).** If the current budget has room for
  additional catches, test one fixed reader or ranking change against the
  same draft. Count lost catches even when the net is positive. If the
  reference target is unattainable under the mapping, distinguish that from
  poor ranking; do not enlarge the budget to make the result pass.
- **New transcription (#2281, #2284).** If the paired breakdown shows
  recoverable missing reads, distinguish missing evidence from failed
  decoding with usable ink. Test one change with fixed boxes and weights;
  measure lost correct bars and newly hidden errors, including neighbors.
  Prefer a targeted reread to global scaling only if its measured trade-off
  warrants it. Validating a repair is necessary, not evidence it is correct.
- **Training data (#2283).** [Choose the reference for the image](#choose-the-reference-for-the-image).
  Before spending on training, check whether the
  [paired inputs](synthetic-protocol.md#w9c-paired-score-and-image-qualification)
  and independent evaluation can support the intended claim. More scans of
  one work do not add independent works. A third engine cannot repair a split.
  Diagnose visibility, attachment, crop and actual loss separately. Keep
  ordinary pages and continuations in scope. If support is insufficient,
  report feasibility only; do not move monitoring works or tune on evaluation
  examples. For a scan test fix source, layout, engine, labels, loss
  masks, initialization and exposure order. Changed fingering values or an engine
  mix are different interventions. Use the [W9c comparison protocol](training-protocol.md#w9c-matched-data-comparisons).

These are experiment choices, not permission to execute. Preserve prior
baselines and [privacy boundaries](requirements.md#omr-req-015-privacy-and-fixture-provenance).
A win on one task cannot cancel a loss on the other under the
[W9 requirements](requirements.md#omr-req-034-w9-recognition-and-model-evaluation).
W9c grants no pilot, deployment or automatic release.

### A small check before a costly ranking comparison

For one revealed fold, let `E` be the set of reference measures on `G` with
at least one unmasked L1 error in `D`. Let `T(g)` be the draft addresses
that would catch the error measure `g`. Frozen flags
`F` catch exactly the set `{g in E : T(g) intersects F}`. Count each target
once, even if two flags reach it. A missing draft bar may share its preceding
anchor with a different error. Thus `min(flag count, error count)` is not
in general the attainable count.

Under the [scorer's attribution](../src/sheet_music_omr/evaluation/scorer.py),
group errors by their primary draft address: match, preceding matched draft
for an omission, or the leading fallback. Include attributed extra draft bars
as additional triggers. Check that each trigger reaches only one primary
group. If so, one flag at the primary address covers the whole group and no
other flag can do better for that group. The exact ceiling is the sum of the
largest group sizes up to that fold's budget. If groups cross, the shortcut
is invalid. Do not guess a ceiling from incomplete inputs. Sum counts across
folds before dividing; an empty error set has no recall. This is a
post-reveal diagnostic, never an oracle flag list for selection.

[compare_review_flags](../src/sheet_music_omr/evaluation/review_opportunity.py)
is a stand-alone observer for this check. Use one fixed set of draft scores
and their masked tables per scope, with the same two frozen rankings at both
budgets. The caller authenticates the roster, fold membership, masks, score
identity and prior freeze. The observer checks consistency, not provenance.
Keep its measure addresses private. The [self-authored controls](../tests/test_review_opportunity.py)
exercise omissions, extra bars, masks and the original W2 recall on a common
draft. They do not replay a model or attach this observer to a campaign.
