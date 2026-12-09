# First R2 APT release consumption ledger

This is the initial, unconsumed ledger for the
[first-release protocol](r2-apt-first-release.md). It grants no effects. Start
only after the applicable Delivery Wave and reviewed protocol are accepted on
`main`. Before each bounded effect, durably charge its start here, including
failed, partial and ambiguous attempts. Retain sanitized outcomes and the
finished ledger with the evidence. If the remaining balance cannot be
established, stop. Do not put private identifiers, credential values, private
paths or raw sensitive diagnostics in this record.

| Bounded effect                                                 | Charged | Ceiling |
| -------------------------------------------------------------- | ------: | ------: |
| Provisioning/configuration mutation attempts                   |       0 |      40 |
| Probe object mutation attempts, including cleanup              |       0 |      16 |
| Of those, attempts reserved for deleting the four probe keys   |       0 |       4 |
| Probe-specific cache purge requests                            |       0 |       1 |
| Owner-instructed Official release dispatches                   |       0 |       1 |
| Incremental first-month provider charges and reservations, USD |       0 |       5 |
| Retained and reserved bucket bytes                             |       0 | 250 MiB |

The effect scope, resource-count ceilings, maximum retained bytes and exact
retry, stop and cleanup boundaries are in the accepted Wave. A spent dispatch
cannot be recovered by rerunning the job or issuing another dispatch. Append
sanitized dated entries with the operation class and outcome as work proceeds;
if an outcome remains unknown, say so without assuming it failed.

Before any upload, inventory confirmed retained bytes and reserve a conservative
upper bound for every object that the operation may add, including a partial or
ambiguous upload. For the workflow dispatch, bound the three original DEBs and
all indexes and signed pointers it can emit before charging the reservation.
Stop if that bound cannot be established or confirmed bytes plus reservations
would exceed the ceiling. Replace a reservation with confirmed object size
only after observing the outcome; count an unknown outcome at its full reserved
size. Release bytes only after deletion or non-creation is confirmed. Record
the reconciliation and the running byte balance with each dated entry.

For charges, account for both incurred and committed incremental provider
charges, including a conservative bound for unbilled or in-flight usage. Use
the greater of available metered billing and a conservative estimate at current
provider list prices without assuming a free allowance. Reserve the upper bound
before each operation, then reconcile it without counting the same charge
twice. Include one month's storage for retained objects. If an operation's
maximum cost cannot be bounded, usage is unavailable or the balance is unknown,
stop instead of treating a forecast as an actual charge.
