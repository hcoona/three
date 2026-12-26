# Running selected pytest workers

Basis: [Engineering authority](../../../../repo/docs/02-architecture/adr/0014-engineering-authority.md#decision), [native expansion](../../../../repo/docs/05-design/planning.md#where-finer-selection-becomes-known) and [job selection](first-version.md#eng-004).

## ENG-010

After discovery a trusted caller can dispatch the sealed selection of
one pytest project and learn which processes completed that particular
work. Distinguish the session's actual environment and collection,
observations, completed native session and OS exit. A valid-looking
report from another run or worker, an early exit with every phase
present or a failed process with a complete report cannot pass.

The repository and model consumers of the selected job tool stay
ordered. One explicitly independent model partition may overlap the
ordinary suite. A [separately authorized peer](#eng-017) may overlap
only the ordered models. Neither failure nor missing evidence from one process
may discard an independent result. Never run another command to fill a
missing result. This concerns execution integrity, not authorization to
narrow the plan or the whole CI verdict. See [worker contract](../04-contracts/pytest.md)
and [acceptance](../06-acceptance/pytest.md#eng-010).

## ENG-014

The caller of [ENG-010](#eng-010) may propose additional independent
models under the [repository agreement](../../../../repo/docs/03-requirements/engineering-platform.md#platform-010).
Before any worker starts, require current checkout authorization for
**every** additional independent family, even if the order and discovery
agree. A changed manifest, an unapproved sibling or a mixture of
approved and unapproved work cannot qualify. Preserve the existing
[batch boundary](../04-contracts/pytest.md#enrollment) on admission,
including the barrier after a failed neighbor. Later collection drift
must prevent a pass. See [acceptance](../06-acceptance/pytest.md#eng-014).

## ENG-017

**Agent summary, 2026-12-25.** In the Three verification-cost review
the maintainer agreed to prototype an optional second pair and adopt
it only with measured whole-run benefit, preserved coverage and
independent review. The independent process can finish later than
regular tests; adding work to it need not shorten the wait. The slot
names and enrollment format are engineering choices.

A caller can move explicitly reviewed independent families into a
separate non-CLI process alongside ordered models. Keep the current
schedule by default. A first-wave approval alone cannot authorize
this pairing. Apply [ENG-014](#eng-014) before any dispatch. Observe
both first processes through exit and stream handling or terminal
loss before starting either second process. Attempt each slot once;
join both late observations before replying. Retain all four physical
identities, failures and gaps for [assessment](assessment.md#eng-013)
without changing the logical work. See [acceptance](../06-acceptance/pytest.md#eng-017).
