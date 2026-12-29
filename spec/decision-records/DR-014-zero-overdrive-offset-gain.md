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
  `sim/characterization-report-klt-0.8.0.md` §1 → "Which gain refers the spread to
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

**Sampling qualification.** The exceedances above are under
nearest-sample selection (Decision 1). Their margins over 8 mV are
0.806 % (`tt_mm`), 0.039 % (`ss_mm`), 1.56 % (`ff_mm`), 1.55 % (`sf_mm`) and
0.025 % (`fs_mm`). How far G₀ moves under another sampling rule was **not
measured on any corner**. The only comparison is schematic, at TT, where an
interpolated pick-off moves the four-point gain by 0.6 % (64.4571 →
64.0527 V/V) and the single +1 mV output by 0.82 % (68.0505 → 67.4944 mV).
Extracted G₀ also subtracts a separately simulated f(0) of 20.6–26.4 mV,
which is zero on the schematic, so neither figure bounds its sensitivity.
No corner's exceedance is established independently of the rule. Every
N = 16 95 % interval also straddles 8 mV.

**N = 200 evidence recorded after this record was drafted** (#154, #412).
At `tt_mm` and `ff_mm` the pick-off runner's draws, referred to the nearest
one-sided secant, give 3σ = 7.1696 and 7.1672 mV with 95 % Wald upper limits
of 7.8739 and 7.8713 mV (report §1, "Calibration sensitivity"). Both are
**below 8 mV**. The N = 16 exceedances at those two corners are therefore not
borne out by the larger sample. The other three corners have N = 16 only.

## Decision (proposed)

1. **Adopt the zero-overdrive gain as the calibration of the near-zero
   offset statistic.** For an ideal-device pick-off transfer *f*
   (Vindiff → v(OUTP) − v(OUTN) at evaluate_start + 0.65 ns):
   `G₀ = [f(+1 mV) − f(0)] / 1 mV`, where `f(0)` is the mismatch-disabled
   control's measured pick-off at Vindiff = 0. The secant is the average
   slope over 0 to +1 mV. **Sampling convention:** every pick-off value
   (the four calibration points, `f(0)`, and each mismatch draw) is the
   transient sample **nearest** evaluate_start + 0.65 ns on that deck's own
   time axis (`offset.py` `_pickoff_value`), with no interpolation. The
   output is regenerating at that instant, so the result depends on this
   selection: the klt-t1 requests' interpolated `.meas ... AT=` cards read
   the same instant differently. On this block's schematic at TT,
   interpolating changed the recorded four-point gain by 0.6 %. That is a
   sensitivity, not a correction factor, and it is not transferred to the
   extracted results. Using it for either polarity assumes this average
   approximates the local gain on both sides of zero. The archive leaves
   the tangent at zero and the error for negative draws undetermined.
   **Scope: 27 °C and 1.8 V only.** f(0) was measured nowhere else, so this
   gain is not carried to any other temperature or supply.
2. **Re-open row 1's ≤ 8 mV stretch disposition**, from "met (1.06×)" to:
   **all five sample estimates exceed 8 mV under the proposed secant
   convention at N = 16, with nearest-sample pick-off selection.** The
   exceedances (0.025–1.56 %) are conditional on that selection, whose effect
   on G₀ is unmeasured. A quadratic tangent puts two below 8 mV, and the
   N = 200 draws at `tt_mm` and `ff_mm` fall below 8 mV.
   All of this is at 1.8 V and 27 °C.
   Under either convention each 95 % interval includes 8 mV. At G₀ the
   one-sided p-values for a breach are 0.3495–0.3815. The population
   stretch disposition stays open.
3. **Retain the 15 mV target and the 8 mV stretch** ratified in DR-002.
   Row 1 grades the input-referred random 3σ of the fixed-time pick-off.
   DR-002 used this early output sample because it gives a continuous
   measure of mismatch before the latch saturates. In extracted simulation
   at **1.8 V and 27 °C**, the largest point estimate across five process
   corners and four tested gains is 8.3813 mV. The largest upper endpoint of
   the **per-corner, central 95 % sampling interval** is 13.3971 mV
   (15/13.3971 ≈ 1.12×). Each interval assumes independent Gaussian draws
   and holds the gain fixed. This supports the target for the linearized
   pick-off statistic. A margin on physical switching thresholds would
   require a decision sweep per mismatch draw or validation of the proxy
   against thresholds across both polarities and the observed draw range.
4. **Close the population stretch decision at a specified gain.** A one-sided
   95 % lower bound above 8 mV at one prespecified corner establishes a
   breach. If searching all five for a breach, control the family-wise error
   at 5 %. A pass requires a one-sided 95 % upper bound at or below 8 mV at
   **each** of the five corners. Otherwise the disposition stays open.
   For one prespecified corner the breach test uses
   `p = Pr[χ²(N−1) ≥ N·(3s_p/8 mV)²]`. Holding the unrounded G₀ estimate
   fixed at its present value, p first falls below 0.05 at **5,498 draws**
   for `ff_mm` (8.1246 mV) and about **21.7 million** for `fs_mm`
   (8.0020 mV). These illustrate the sensitivity to the gap from 8 mV.
   The N = 200 records at
   `tt_mm` and `ff_mm` meet the upper-bound half of the pass rule on the
   near-zero secant (Context); three corners do not yet have them. Separately, a −1 mV ideal-device deck
   per corner tests the use of G₀ over a 1 mV step on both polarities.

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
- **Measure offset at the decision, as the sibling blocks do.**
  [gf180-comparator](https://github.com/2AMLogic/gf180-comparator/blob/79b3eed69f25deb3cb3c749dd447e02aae3f857e/sim/comparator-offset-tran/README.md)
  (transient Monte Carlo, N = 200, 45 PVT points) and
  [sg13g2-comparator](https://github.com/2AMLogic/sg13g2-comparator/blob/a6be1c2a060075e60f0742923c67d20b52102b05/sim/comparator-offset-transient-mc/README.md)
  (33-level staircase per draw, N = 60, 45 points, stretch not met at 27)
  read the input at which each draw's decision flips and need no gain. Not
  adopted **here** because DR-002 ratified this row on the fixed-time
  pick-off and this record only re-reads committed records. The proxy is not
  validated against decision thresholds. A per-draw decision campaign (the
  `offset-bisect` method of DR-007 extended to mismatch draws) would be
  stronger evidence and would supersede this gain choice.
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
  disposition re-opened (DR-014)". The **Basis** cell (condensed by DR-009
  since this record was drafted) points at report §1 and states no stretch
  multiple, so it needs no other change.
- The klt 0.8.0 report carries the proposed analysis. Its 8.0020–8.1246 mV
  results are extracted sample 3σ at 1.8 V and 27 °C on that layout under
  the proposed secant. On ratification, update the active report's gain
  convention and grade each layout from its own measurements. The archived
  campaign leaves the population stretch open.
- Referring the fixed-time pick-off at zero input through G₀ gives
  0.7001–0.7165 mV (0.6515–0.6622 mV at the recorded gain). Subtracting
  that constant shifts the draws' mean and preserves their spread. DR-007
  addresses a separate measurement, the differential input at which the
  comparator decision flips polarity, measured by `offset-bisect`.

## Consequences

- **Matched schematic and extracted estimates.** With the same requalified
  PDK, N = 16 and each transfer's own G₀, the largest schematic 3σ is
  6.7008 mV at `ff_mm` (8/6.7008 = 1.19× stretch margin). The extracted
  estimate there is 8.1246 mV. A larger input pair (Pelgrom:
  σ_ΔV ∝ 1/√(WL)) trades against kickback through Cgd, the interaction
  DR-002 §4 named. The operator retains that design decision.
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
- **The N = 16 schematic comparison is complete.** Report §1 recomputes
  all five matched pairs. Extracted/schematic 3σ ratios are 1.20–1.23×
  at G₀ and 1.028–1.232× at the recorded gains. After ratification,
  [#516](https://github.com/2AMLogic/sky130-comparator/issues/516) covers
  the two schematic N = 200 records, adopting the comparison in row 1,
  and reconciling it with DR-012.
- **The N = 200 records (#154, #412) state other gains** as their headline
  figures. Comparing them with the N = 16 G₀ figures requires re-referring
  them, as report §1 does for the #154 pair.
- **Cross-pollination** (`CLAUDE.md`): the `offset` method was ported from
  sky130-sar-adc's embedded-comparator bench; any post-layout run there
  with a nonzero control mean carries the same bias. Filed as
  [sky130-sar-adc#1203](https://github.com/2AMLogic/sky130-sar-adc/issues/1203).
- Rejecting this proposal leaves the analysis true and recorded in
  `sim/characterization-report-klt-0.8.0.md` §1; it leaves row 1's stretch reading
  resting on a gain 7.5–8.3 % above the measured near-zero secant.
