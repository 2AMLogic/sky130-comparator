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
  [DR-007](DR-007-systematic-decision-offset-row.md) (the decision-referred
  offset measured separately by polarity bisection),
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

1. **The measured intercept is positive.** At Vindiff = 0 the
   mismatch-disabled control gives 21–26 mV at the fixed-time pick-off,
   or 0.6515–0.6622 mV input-referred at the recorded gain. This endpoint
   anchors the calibration of random spread.
2. **Consecutive secants decrease** at every corner. At `ff_mm` they
   are 36.43, 36.34, 35.99 and 34.74 V/V across the measured intervals
   from 0 to +10 mV.

At `ff_mm` the recorded gain is 39.1475 V/V. The positive intercept
contributes 3.53 V/V (y₀ · Σx/Σx²) to that fit. The fitted gain exceeds
each measured secant. Referring the same 16 draws at the measured
0 → +1 mV secant increases 3σ by 7.5–8.3 % across the five corners.

Under this **proposed secant convention**, 3σ ranges from 8.0020 to
8.1246 mV and all five sample estimates exceed 8 mV. Under the recorded
gain they range from 7.39 to 7.56 mV. A free-intercept fit gives
8.18–8.38 mV. Another plausible local estimate, the tangent at zero of a
quadratic through 0, +1 and +2 mV, moves `ss_mm` from 8.0031 to **7.9964 mV**
and `fs_mm` from 8.0020 to **7.9948 mV**. The other three remain above 8 mV.
At N = 16 the sampling interval is [0.763, 1.598] × the point estimate
and straddles 8 mV under every calibration. For `ff_mm` it is
[6.20, 12.99] mV under the proposed secant. Per `CLAUDE.md` agents do not change a ratified
disposition; this record puts the change to the operator.

## Decision (proposed)

1. **Adopt the zero-overdrive gain as the calibration of the near-zero
   offset statistic.** For an ideal-device pick-off transfer *f*
   (Vindiff → v(OUTP) − v(OUTN) at evaluate_start + 0.65 ns):
   `G₀ = [f(+1 mV) − f(0)] / 1 mV`, where `f(0)` is the mismatch-disabled
   control's measured pick-off at Vindiff = 0. The secant is the average
   slope over 0 to +1 mV. Using it for either polarity assumes this average
   approximates the local gain on both sides of zero. The archive leaves
   the tangent at zero and the error for negative draws undetermined.
2. **Re-open row 1's ≤ 8 mV stretch disposition**, from "met (1.06×)" to:
   **all five sample estimates exceed 8 mV under the proposed secant
   convention at N = 16.** A quadratic tangent puts two below 8 mV.
   Under either convention each 95 % interval includes 8 mV, leaving
   the population stretch disposition open. The stretch remains advisory.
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
   line". (b) One ideal-device calibration deck at Vindiff = −1 mV per
   corner would test the use of G₀ for both polarities over a 1 mV step.

## Alternatives considered

- **Keep the records' zero-intercept gain as the basis of record.**
  The nonzero pick-off at zero input contributes to this fitted gain.
  At every extracted corner the gain exceeds each measured secant, and
  dividing by it gives a smaller 3σ than the proposed near-zero calibration.
- **Adopt the four-point free-intercept gain (8.18–8.38 mV).** This fit
  summarizes the full +1…+10 mV range. The +5 → +10 mV secant is 3–5 %
  lower than the 0 → +1 mV secant, and the draws were taken at zero input.
  This fit gives the largest 3σ among the calibrations compared here.
- **Adopt the quadratic tangent.** It accounts for the curvature of one
  interpolation through three points. The proposed convention uses the
  closest measured interval and requires no choice of interpolating curve.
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
  "awaiting ratification" and identifies the exceedance as a sample
  result under the adopted secant convention.
- Referring the fixed-time pick-off at zero input through G₀ gives
  0.7001–0.7165 mV (0.6515–0.6622 mV at the recorded gain). Subtracting
  that constant shifts the mean and preserves their spread. DR-007
  addresses a separate measurement, the differential input at which the
  comparator decision flips polarity, measured by `offset-bisect`.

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
- **Negative-side calibration.** A −1 mV ideal-device deck per corner
  would give the −1 → 0 mV secant for comparison with G₀. Together the
  two secants give a centered slope estimate, `[f(+1 mV) − f(−1 mV)] / 2 mV`.
  Agreement would support the convention at that spacing. Three finite
  samples cannot establish equality of the one-sided derivatives at zero.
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
  resting on a gain 7.5–8.3 % above the measured near-zero secant.
