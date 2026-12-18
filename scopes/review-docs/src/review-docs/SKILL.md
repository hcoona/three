---
name: review-docs
description: Review repository documentation or a documentation diff for stale instructions, competing rules, unnecessary history, misattribution and unsupported claims. For the merits of an architecture decision, prefer review-adr when available.
---

# Review repository documentation

Start with the requested files or diff. Identify the reader, the task
and the document that owns the rule. Follow only the references needed
to check a claim. Consult Git history when the current sources leave a
material question open.

- Walk through the instructions on the current checkout. Verify paths
  and inspect commands before considering a safe reproduction. For a
  changed rule, check the nearest example or acceptance case for drift.
- Ask what a reader would do differently without a historical passage.
  Leave obsolete steps and running change logs to Git history.
  Preserve needed migration conditions, active workarounds, original
  inputs and decision rationale.
- Compare repeated rules with their authoritative source. Flag copies
  that conflict or require separate maintenance. A short linked reminder
  at the point of use can help the reader.
- For disputed intent, check the exact passage and speaker. Separate
  questions, proposals and acceptance. Leave original inputs intact.
- When originals change, apply the repository's review rules to both
  sides of the full diff. Look for edits mixed with appends, lost paths
  and changed meaning or qualifications. Follow moved citations to the
  same passage and speaker. Report any missing review or confirmation.
- For a claimed guarantee, follow a concrete failure from the requirement
  to the implementation and the check that would catch it. Distinguish
  an accepted requirement, a model property, a probe and behavior observed
  in the shipped tool. Flag evidence that no longer covers the change.

Return findings in order of impact. Cite each affected location and the
evidence, explain the reader's likely mistake and suggest the smallest
fix. Separate open questions from defects. If no findings are supported,
say so and note any material verification gaps. Edit only when requested.
