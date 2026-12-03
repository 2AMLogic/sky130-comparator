# DR-014: Zero-overdrive gain for the Offset sigma statistic; the ≤ 8 mV stretch disposition re-opened

- **Status**: proposed
- **Date**: 2026-12-03
- **Decided by**: *not yet decided* — proposed by issue
  [#504](https://github.com/2AMLogic/sky130-comparator/issues/504)'s Builder
  pass; ratification or rejection is an operator decision. This record
  changes **no bound**. Until its status becomes `ratified`, row 1's
  published stretch reading is the one the records state, and this record
  may not be cited as a disposition.
- **Related**: [DR-002](DR-002-target-spec-ratification.md) §1 (ratified the
  Offset sigma bounds and left the tight-sigma compliance claim open),
  [DR-005](DR-005-full-corner-campaign.md) (corner coverage),
  [DR-007](DR-007-systematic-decision-offset-row.md) (the layout-induced
  systematic term whose pick-off face is what biases the recorded gain),
  [DR-012](DR-012-requalification.md) (the records this analysis reads).
  Evidence: the five extracted `offset` records
  `sim/comparator-decision/records/20261122-123618-a22c816.md` …
  `…/20261122-123622-a22c816.md`, re-derived by
  `sim/comparator-decision/offset-gain-calibration.py` and documented in
  `sim/characterization-report.md` §1 → "Which gain refers the spread to
  the input".

## Context

DR-002 ratified the Offset sigma row at ≤ 15 mV (target) / ≤ 8 mV
(stretch), 3σ, input-referred, post-calibration-free, and said in so many
words that the bound was ratified while "the *compliance claim* at a tight
sigma level stays open". The claim was then read off the records' own
figures: from the 2026-11-23 rebuild until #504, row 1 of the
characterization report said "stretch met, 1.06×" on a worst cell of
7.5606 mV 3σ, and the README Basis cell still does.

Those figures rest on one gain. `run.py offset` refers each mismatch
draw's pick-off to the input as `pick-off / G`, with G a **zero-intercept**
least-squares slope through four ideal-device points at +1, +2, +5 and
+10 mV. On the extracted DUT two measured facts break that fit's
premise:

1. **The intercept is not zero.** The mismatch-disabled control's pick-off
   at Vindiff = 0 is 0.6515–0.6622 mV input-referred at every `_mm` corner
   (the layout-induced systematic term this row records and DR-007
   disposition separately) — 21–26 mV at the pick-off, against a +1 mV
   calibration output of 49–64 mV.
2. **The transfer is concave.** Consecutive secants of the same calibration
   fall monotonically at every corner — 36.43 → 36.34 → 35.99 → 34.74 V/V
   at `ff_mm` — so there is no single gain over 0–10 mV.

A zero-intercept fit through a curve with a positive intercept absorbs the
intercept into its slope: 39.1475 V/V at `ff_mm`, of which 3.53 V/V is the
intercept's leakage (y₀ · Σx/Σx²) and which exceeds every secant slope on
the measured range — it is the slope of the transfer nowhere on it. Because
every draw is divided by that gain, the recorded input-referred σ is
**understated by 7.5–8.3 % at all five corners**.

Re-referring the *same* 16 draws at the slope the draws actually sit on —
the 0 → +1 mV secant from the measured zero-input endpoint, 36.4302 V/V at
`ff_mm` — moves 3σ from 7.39–7.56 mV (all five clear 8 mV) to
**8.0020–8.1246 mV (all five exceed it)**; a four-point free-intercept fit
gives 8.18–8.38 mV. The N = 16 sampling interval is [0.763, 1.598] × the
point estimate — [6.20, 12.99] mV at `ff_mm` — and straddles 8 mV under
every calibration. Per `CLAUDE.md` agents do not change a ratified
disposition; this record puts the change to the operator.

## Decision (proposed)

1. **Adopt the zero-overdrive gain as the calibration of the near-zero
   offset statistic.** For an ideal-device pick-off transfer *f*
   (Vindiff → v(OUTP) − v(OUTN) at evaluate_start + 0.65 ns):
   `G₀ = [f(+1 mV) − f(0)] / 1 mV`, where `f(0)` is the mismatch-disabled
   control's pick-off at Vindiff = 0 — the **measured** endpoint, neither
   assumed zero nor fitted. Input range 0 to +1 mV. Assumption: *f* is
   smooth at zero, so the positive-side slope is the negative-side slope
   (Consequences, "the negative-side slope is an assumption").
2. **Re-open row 1's ≤ 8 mV stretch disposition**, from "met (1.06×)" to:
   **not met on the zero-overdrive gain at N = 16 — exceeded at all five
   extracted `_mm` corners on the sample estimate, 8.0020–8.1246 mV, by
   0.02–0.04 % at `ss_mm`/`fs_mm`, 0.8 % at `tt_mm` and 1.6 % at
   `ff_mm`/`sf_mm` — and not established in either direction at 95 %
   confidence.** Recorded, not relaxed. The stretch figure was never a
   compliance requirement and does not become one.
3. **Bounds unchanged**: target ≤ 15 mV, stretch ≤ 8 mV, 3σ, input-referred,
   post-calibration-free, exactly as DR-002 ratified them. **The target
   disposition is unchanged**: met at every corner under every calibration
   (8.38 mV worst point estimate), with the 95 % upper bound at ≤ 13.40 mV
   (≥ 1.12× margin) under every calibration.
4. **What retires the open state**: (a) the N = 200 extracted campaign
   ([#412](https://github.com/2AMLogic/sky130-comparator/issues/412))
   reported at G₀ narrows the interval on σ to about −9 %/+11 %. That
   settles the stretch only if the point estimate moves more than ~11 %
   away from 8 mV. If it stays within a few percent of the line, as the
   N = 16 estimate does, establishing the exceedance at 95 % confidence
   would take O(10⁴) draws, and the honest disposition is "at the stretch
   line" — a design decision, not a measurement, moves it; (b) one
   ideal-device calibration deck at Vindiff = −1 mV per corner, verifying
   `f'(0−) = f'(0+)` (same Consequence).

## Alternatives considered

- **Keep the records' zero-intercept gain as the basis of record.**
  Rejected: it is biased high by the layout-induced intercept at every
  extracted corner, it is not the slope of the transfer at any calibrated
  input, and the "stretch met" reading exists only because of that bias.
  The records themselves are not wrong — they state their fit — but the
  fit does not measure what the bound is stated on.
- **Adopt the four-point free-intercept gain (8.18–8.38 mV).** Rejected as
  the primary calibration: it is an unbiased estimate of the *average*
  slope over +1…+10 mV, but 62 % of its least-squares weight sits on the
  +10 mV point, in the region where the slope has fallen 3–5 % below its
  zero-overdrive value, while the draws were taken at zero input. Kept as
  the upper sensitivity bound.
- **Change the stretch figure.** Rejected: `CLAUDE.md` — agents do not
  relax a ratified spec to make results pass. Nothing here says 8 mV was
  the wrong number; it says the as-drawn block is at the line.
- **Leave row 1 as "stretch met" with a prose caveat.** Rejected: DR-007
  records why prose caveats failed to keep the systematic term visible. A
  reading that reverses on the calibration choice belongs on the row.

## Spec lines affected

If and only if this record is ratified:

- `README.md` target-spec table, **Offset sigma** row — **Target** and
  **Stretch** cells byte-unchanged. The **Status** cell gains "stretch
  disposition re-opened (DR-014)"; the **Basis** cell's "clears the ≤ 15 mV
  target **1.98×** and the ≤ 8 mV stretch figure **1.06×** — still not
  re-opened" is superseded by the zero-overdrive reading. (That cell is
  also the subject of #253 / PR #288; whichever lands second reconciles
  the other.)
- `sim/characterization-report.md` already carries the analysis and marks
  the change **proposed**; on ratification its summary row 1 drops
  "awaiting ratification" and reads the stretch column as "no".
- No other row, bound, DR or record changes. DR-007 is untouched: G₀ moves
  the pick-off-referred systematic term from 0.6515–0.6622 to
  0.7001–0.7165 mV, which is DR-007's quantity to disposition, not this
  record's.

## Consequences

- **The block sits at its stretch line**: 3σ ≈ 8.0–8.1 mV at G₀ against a
  figure the same topology cleared at 1.49× at the schematic level before
  layout. Closing it is a design decision — a larger input pair (Pelgrom:
  σ_ΔV ∝ 1/√(WL)) trades against kickback through Cgd, the interaction
  DR-002 §4 named — or acceptance that the stretch is not met. Neither is
  decided here.
- **The measurement should report G₀.** `offset.py` should print the
  zero-overdrive gain beside its recorded fit and add negative-side
  calibration points. It is in the T1 item-9 attestation inventory, so
  that change re-mints the attestation; it is follow-on work
  ([#515](https://github.com/2AMLogic/sky130-comparator/issues/515)), not
  part of this record.
- **The negative-side slope is an assumption until measured.** No deck
  below 0 mV exists. A single −1 mV ideal-device deck per corner (five
  decks) gives the −1 → 0 secant to compare with 0 → +1; smoothness
  predicts 36.5 V/V against 36.43 at `ff_mm` (+0.25 %). If the two
  disagree, negative-side draws must be referred at their own gain.
- **Schematic-side records carry the same convention on curves that also
  bend** (concave at `tt_mm`/`ss_mm`/`fs_mm`, expansive above 5 mV at
  `ff_mm`/`sf_mm`), so the schematic→post-layout ratios in row 1 inherit a
  calibration choice on both sides. Not re-derived in #504; tracked in
  [#516](https://github.com/2AMLogic/sky130-comparator/issues/516), which
  depends on this record's outcome.
- **#412 must report at G₀**, or the N = 200 and N = 16 figures will sit
  on two different gains and the pair will not be comparable.
- **Cross-pollination** (`CLAUDE.md`): the `offset` method was ported from
  sky130-sar-adc's embedded-comparator bench; any post-layout run there
  with a nonzero control mean carries the same bias. Filed as
  [sky130-sar-adc#1203](https://github.com/2AMLogic/sky130-sar-adc/issues/1203).
- Rejecting this proposal leaves the analysis true and recorded in
  `sim/characterization-report.md` §1; it leaves row 1's stretch reading
  resting on a gain the data show is 7.5–8.3 % high.
