# DR-009: Target-spec table Basis column condensed to method + links — evidence consolidation

- **Status**: **proposed** — drafted under @rjwalters' operator ruling of
  2026-11-15 (attended `/fleet:decide` round 20261111-r14, q94, recorded on
  issue #253), which approved this record's drafting and the Basis-column
  condensation as filed. Per the 2026-08-19 ratification-via-PR ruling, this
  record is an ordinary PR: Judge review plus Champion/operator merge, and the
  ratification is **not** the agent's to give. A PR carrying this record arms
  the ratification hold and parks for operator release.
- **Date**: 2026-11-16
- **Decided by**: builder agent, issue #253 (scope per the operator ruling and
  the Champion's review of 2026-11-15)
- **Supersedes**: none — changes no prior record; it disposes the *format* of
  the ratified table's Basis column, which no earlier record addressed (DR-002
  ratified row bounds and dispositions; DR-002 itself added Basis-column text,
  and later records added more — this record ends that growth mode).
- **Superseded by**: (none while this record stands)
- **Related**: #253 (this issue, including the Champion escalation comment and
  the operator ruling it carries), #148 and #130 (the two hand repairs of
  already-stale Basis cells — the failure mode this record removes),
  [DR-002](DR-002-target-spec-ratification.md),
  [DR-004](DR-004-comparator-preamp-supersession.md),
  [DR-005](DR-005-full-corner-campaign.md),
  [DR-006](DR-006-post-layout-noise-headroom-reopened.md),
  [DR-007](DR-007-systematic-decision-offset-row.md) (the owning records the
  condensed cells now link), `sim/characterization-report.md` (the evidence
  hub the condensed cells point at, and the new home of the three prior-art
  figures that existed only in `README.md`), `spec/README.md` ("A DR is owed
  the first time that table's rows are ratified, changed, or rescoped" — the
  ratified table's own column text is the artifact being changed here, so the
  record is owed even though no value moves).

## Context

The four graded rows' **Basis** cells in the top-level `README.md`'s
target-spec table had grown into a per-campaign narrative log: lines 142–145
measured 10654, 13566, 8080 and 8303 characters — ~40 KB, ~76% of the 53073-byte
file (measured at base commit `b5cec032`, after the 2026-11-23 report
rebuild, DR-012). Campaigns appended findings to the cells, which twice went
stale and needed hand repair (#148, #130). The long cells made the table
difficult to read and review. Most figures already had local records. The
Decision below identifies the prior-art figures moved into the report. Whether the
ratified table's Basis column is a front door that may link to its evidence or
a self-contained compliance record that must carry it inline is a preference,
not something a measurement settles — the Champion escalated it (#253), and the
operator ruled for the linking form.

## Decision

The **Basis** cell of each of the four graded rows (Offset sigma,
Input-referred noise, Decision time vs. overdrive, Kickback) is condensed to:

1. the row's **measurement method** (one to two sentences — instrument,
   statistic, grid, controls), and
2. **links** to the owning decision records and the row's section of
   `sim/characterization-report.md`, which carries all figures, corner tables,
   ratios, confidence intervals, caveats and the verdict.

The Parameter, Status, Target and Stretch cells of all five rows are carried
verbatim — **no bound, status, or `spec/` figure changes**. The Supply/power
row (DRAFT/OPEN) is out of scope and untouched. For each graded row, readers
follow the report link for the binding measurement, campaign history and
verdict. For example, the offset and timing Status cells identify ratification.
Their measured margins are in §§1 and 3 of the report.

Before removing the Basis prose, the figures were checked against the local
decision records, evidence records and report using `grep -rlF` and
word-boundary matching. Three SAR-ADC comparisons needed a new local home
in the report — offset
mean 35.24 mV / stdev 97.08 mV (N=16, `tt_mm`, first-pass `W = 4 µm` sizing),
noise 0.7064 mV rms differential (`tt`/27 °C), and decision time
0.5325–1.3975 ns across a 0.5–50 mV sweep (`tt`/27 °C). Per the ruling these
were **moved, not dropped**: `sim/characterization-report.md` now carries a
"Prior art — sky130-sar-adc" section holding all three verbatim, framed as
same-PDK context rather than as measurements of this block. Derived figures
stated only as arithmetic in the prose (margin ratios, percentage breaches,
ratio spans over stored raws) were not carried cell-by-cell: each is
re-derivable from raw figures the records and the report already commit.

The noise Basis preserves the distinction in
[DR-005, Decision item 3](DR-005-full-corner-campaign.md#decision).
The AC bench integrates both preamp branches at the differential output over
1 kHz–1 GHz. Its historical √2 multiplier counts the second branch again.
Report §2 compares the historical scaled values with the unscaled VINP-only
logs. The clocked model injects preamp, latch steering-pair and tail noise. Its fixed-time
pick-off and final-decision cross-check omit the regenerative and reset PMOS
noise. DR-006 Amendment 1 uses the gain-calibrated pick-off at its designated
closure corner.

From this record on, Basis cells stay at method + links: new campaign results
land in `sim/characterization-report.md` (and, when a disposition changes, in
a decision record) and are **not** appended to the table's cells.

## Alternatives considered

- **Keep the Basis cells self-contained** (carrying the history inline) — the
  status quo that produced the ~40 KB cells, the two stale-repair passes, and
  the unreviewable diffs. Declined by the operator ruling (option (a) chosen
  over this).
- **Keep the verdict and binding figure in each Basis cell.** The GF180
  comparator uses this format and links to its evidence ledger. It lets an
  integrator read compliance directly in the table. The ruling on #253 puts
  those results in the linked report so future campaigns have a single place
  to update the Basis evidence. [GF180 comparator table](https://github.com/2AMLogic/gf180-comparator/blob/1909fc6fb77b2b4de8277c7423985971e71500ae/README.md)
- **Move the whole target-spec table into `spec/`** and leave a pointer in
  `README.md` — would relocate the ratified artifact this repo's convention
  deliberately keeps in the top-level README (`spec/README.md` records why).
  Not offered in the ruling's option set; declined.
- **Condense without a decision record** — rejected outright: `CLAUDE.md`
  routes every change to the ratified table through `spec/` plus a decision
  record, and `DR-002` already disposes Basis-column text, so editing that
  text needs a record disposing the change.

## Spec lines affected

No target, stretch, or status value changes on any row. What this record
changes is the **Basis column text of rows 1–4** of the target-spec table in
`README.md` (Offset sigma, Input-referred noise, Decision time vs. overdrive,
Kickback), plus the standing convention for how that column grows. The
Supply/power row (row 5) is untouched. `spec/README.md`'s claim that the
table "is ratified via a decision record" is unaffected — this record is that
decision record for this change.

## Consequences

- **Table size.** Each of the four graded Basis cells now takes less than
  1.3 kB. With the revised Basis cells and re-qualification summary,
  the README measures 15,864 bytes, down from 53,073 at the base revision.
- **Scope of the drift fix.** The Basis cells now link to campaign results.
  Method parameters and links still need review when a bench changes. Status
  cells can still contain historical coverage claims. For example, the
  Kickback Status names the three original anchors, while report §4 gives the
  target and stretch outcomes for all seven measured corners.
- **`sim/characterization-report.md` gains a section it did not have**
  (prior-art context), making it the single home for the sky130-sar-adc
  comparison figures.
- **No gate changes; report edits are not gate-free**: nothing in `scripts/`,
  `sim/selftest.sh`, or `.github/workflows/` parses the Basis prose
  (re-verified on this tree), so the condensation changes no gate's logic, and
  `sim/selftest.sh --quick` and `scripts/check-integrator-view.py gate` pass on
  the condensation commit. But condensing moves campaign results into
  `sim/characterization-report.md`, whose bytes the freshness pin in
  `sim/characterization-envelope.json` covers. The recurring maintenance cost
  this record's convention imposes depends on the file edited:
  - **Report-only edit**: refresh the characterization envelope with
    `python3 scripts/characterization-envelope.py --update`, then check item 10.
    `evidence/item10.json` hashes `README.md`, `LICENSE`, `spec/README.md` and
    `.github/workflows/t1-signoff.yml` and records the exit status of its
    inventory's envelope-freshness command; it does not hash the report, so a
    report-only change needs no new attestation as long as that check still
    passes. A prior report-only correction (`e0ee6828`) changed only the
    report and the envelope.
  - **Edit to `README.md` or `spec/README.md`**: re-attest item 10 with
    `klt signoff --attest 10 --inventory attest/item10.json -o evidence/item10.json`
    (per `manifests/README.md`), because those files' hashes are in the
    attestation.
  - **Both** (as in this change, which edits the report and the README): refresh
    the envelope first, then re-attest item 10.
- **Ratification path**: merging this record's PR ratifies the condensation
  per the standing two-key mechanism; the record is filed **proposed** so the
  hold applies by construction.
