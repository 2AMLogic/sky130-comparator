# Characterization report — sky130-comparator

The one aggregated, current artifact T1 item 8 names: every target-spec row,
its ratification status, its bounds, the measured figure at every condition
that has one, and the committed evidence record each figure rests on.

This document is the evidence cited for **T1 item 8** in
[`manifests/sky130-comparator.json`](../manifests/sky130-comparator.json). See
[`manifests/README.md`](../manifests/README.md) → "Item 8 — the characterization
report, and what its `met` row does not establish" for what that citation does
and does not prove.

**Rebuilt 2026-11-23 from the re-qualification campaign's records (issues
[#179](https://github.com/2AMLogic/sky130-comparator/issues/179) /
[#361](https://github.com/2AMLogic/sky130-comparator/issues/361)).** This comparator’s
re-qualification campaign used open_pdks `f6eeac7dad08…` and ngspice-47.
Extraction used klt 0.8.0 and KLayout 0.30.12 at the 0.35 µm resistor
geometry. The 28 schematic rows cite their direct successors. The 36
extracted rows cite the corrected records at the end of their two-link chains.
[`check-requalify-plan.py`](comparator-decision/check-requalify-plan.py) gates
that discharge in `sim/selftest.sh`. The old/new movement itself — what moved,
by how much, and past which stated tolerance — is recorded in
[DR-012](../spec/decision-records/DR-012-requalification.md).

**Row 5 and §5 were rebuilt 2026-12-16** from the DR-015 supply-power
campaign's 16 records (one batch job at `df5881aa`, issue #568), which
graded the row for the first time.

**§1's resumable-runner subsection gained its second anchor 2026-12-22** from
the `ff_mm`/27 °C N=200 post-layout campaign the operator authorized that day
(issue #154), measured on the #127 route as two chunks with a stop and a
resume between them.

## How to read this report

- **Sources.** The five rows draw their measurements from this comparator’s
  [append-only records](comparator-decision/records/) and the support deck
  named in §5. The prior-art section cites the SAR-ADC’s own measurements and
  tool versions. Ratios and margins use the values reported by each source.
- **It does not set or interpret bounds.** Ratification status and bounds come
  from the [top-level `README.md`](../README.md) target-spec table and the
  decision records that dispose it (DR-002, DR-004, DR-005, DR-006, DR-015).
  Per
  `CLAUDE.md`, nothing here relaxes a ratified bound, and no row is rendered
  compliant that the specs do not support.
- **What each row's verdict rests on.** The **Supply / power** row was ratified
  by [DR-015](../spec/decision-records/DR-015-supply-power-at-100mhz.md) at
  bounds set after measurement. It meets its target on both netlists; its
  stretch holds only on the extracted netlist, whose lower figure rests on the
  extractor's lumped wire resistance (§5). For the **Input-referred noise** row,
  DR-006 Amendment 1 closed the target basis on historical clocked evidence.
  The operator ruled on 2026-12-25
  ([#509](https://github.com/2AMLogic/sky130-comparator/issues/509), Option B of
  [DR-013](../spec/decision-records/DR-013-noise-normalization-and-dr006-reconciliation.md))
  that whole-comparator target compliance is re-opened and the AC stretch
  failure is carried: the loop-broken 1 kHz–1 GHz preamp integral breaches
  0.6 mV at three of seven extracted corners.
- **Row 1's stretch reading depends on which gain refers the spread to the
  input** (since
  [#504](https://github.com/2AMLogic/sky130-comparator/issues/504)). The
  records use a zero-intercept gain 7.5–8.3 % above the measured 0 → +1 mV
  secant. Under the proposed secant convention all five sample estimates
  exceed 8 mV, with a worst case of 8.1246 mV. A quadratic tangent puts
  `ss_mm` and `fs_mm` just below 8 mV. At each corner the N=16 interval
  straddles the line with either estimate of the local gain. The summary marks the
  disposition change **proposed**
  ([DR-014](../spec/decision-records/DR-014-zero-overdrive-offset-gain.md))
  until an operator ratifies it. The fixed-time random pick-off statistic
  meets the 15 mV target at the five extracted corners at 1.8 V and 27 °C
  under each of the four tested gains.
- **Freshness is enforced, not asserted.** See
  [Freshness enforcement](#freshness-enforcement) at the end: a drifted report
  or a drifted indexed local artifact makes T1 item 8 grade non-`met`.

## Provenance and pinning

This comparator’s re-qualification records identify the following inputs to
the [measurement runner](comparator-decision/run.py).

| Axis | Pin |
|---|---|
| PDK | sky130A @ open_pdks `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` ([`sim/pdk.json`](pdk.json)) |
| Simulator | ngspice-47 (the campaign records' own environment; [`sim/toolchain.json`](toolchain.json) pins the ≥ 46 floor) |
| Harness | `sim/harness` 0.1.0 |
| Schematic DUT | `design/comparator.sch` → `./design/netlist.sh` → `sim/comparator-decision/testbench/comparator_core.spice` |
| Post-layout DUT | `layout/comparator.gds` → `klt extract --parasitics` → `layout/comparator.pex.spice`, extracted under **`klayout-tools==0.8.0` on `klayout==0.30.12`** at the **0.35 µm** `res_high_po` geometry (issue #123), on the `f6eeac7` PDK install — the pins `docs/environment-setup.md` records, CI installs, and `layout/extract_pex.py` asserts (extracted per-net series R is **not** stable across klt/klayout builds — up to 2.30× apart on this block) |
| Topology | DR-004 static preamplifier + StrongARM latch, with DR-003's soft-clock shaper on the clock port |

**The re-qualification campaign changed three things at once on the extracted
side** — geometry (0.42 µm → 0.35 µm resistors, issue #123), extraction pins
(klt 0.6.0/0.30.10 → 0.8.0/0.30.12) and the PDK/ngspice environment — so the
old→new post-layout movement is the bundle, not any one term. On the schematic,
only the PDK and simulator changed. Regeneration times at +50 mV, kickback
peaks, AC noise estimates and reset currents matched at the displayed
precision. At `tt`/27 °C the mismatch-disabled schematic bisection midpoint
moved from −0.0391 to +0.0391 mV. The brackets meet at zero, and the
0.0782 mV difference is within the 0.1 mV bisection tolerance.
[Superseded bisection](comparator-decision/records/20261002-000502-e2b808c.md) ·
[Re-qualified bisection](comparator-decision/records/20261121-080004-4d73da9.md)

**Graded PVT corner set** (the seven `--dut extracted` rows below use it):
`tt`/27 °C, `ss`/−40 °C, `ff`/125 °C, `sf`/−40 °C, `sf`/125 °C, `fs`/−40 °C,
`fs`/125 °C. The Offset sigma row runs on the five `_mm` local-mismatch corners
at 27 °C instead (`tt_mm`, `ss_mm`, `ff_mm`, `sf_mm`, `fs_mm`) because mismatch
sampling is not a PVT axis; the reset-integrity screen behind the Supply/power
row's current column uses its own five-point set (`tt`/27 °C, `ss`/−40 °C,
`ss`/125 °C, `ff`/−40 °C, `ff`/125 °C). Each row states which set it used.

**Post-layout parasitic model, where it is coarse.** The extraction is a single
lumped star R per net. `GND` (6.56 kΩ) and `VDD` (2.13 kΩ) together carry 48.7 %
of the block's 17.81 kΩ total series R, where the real drawn supply is a wide
low-impedance shape. The lumped-star model is a **limitation**: this report
does not establish the size or sign of the supply-network contribution to
offset, noise, delay or kickback, and no controlled comparison bounds it. See
[`sim/comparator-decision/README.md`](comparator-decision/README.md) →
"Parasitic model, and where it is coarse".

## Summary — the five target-spec rows

| # | Row | Status | Target | Stretch | Worst measured (post-layout unless noted) | Target met? | Stretch met? |
|---|---|---|---|---|---|---|---|
| 1 | Offset sigma | RATIFIED (DR-002, coverage by DR-005). Stretch disposition change **PROPOSED** (DR-014, awaiting ratification) | ≤ 15 mV, 3σ | ≤ 8 mV, 3σ | Extracted fixed-time pick-off, random 3σ at `ff_mm`, 1.8 V, 27 °C, N=16. Recorded gain gives 7.5607 mV. Proposed 0 → +1 mV secant gives **8.1246 mV** | **yes** for the linearized pick-off at all five measured corners. Across the four fixed gains, the largest per-corner 95 % interval endpoint is 13.40 mV (1.12× margin, independent Gaussian draws) | Recorded-gain sample estimates clear 8 mV (1.06× worst case). All five exceed 8 mV under the proposed secant with nearest-sample selection (8.0020–8.1246 mV); The exceedances (0.025–1.56 %) are conditional on that rule; G₀'s sensitivity to it is unmeasured. With a quadratic tangent, `ss_mm` and `fs_mm` fall below 8 mV. Every 95 % interval crosses 8 mV at N=16. At N=200 (`tt_mm`, `ff_mm` only) the near-zero secant gives 7.17 mV, 95 % Wald upper limit 7.87 mV, below 8 mV |
| 2 | Input-referred noise | Bounds RATIFIED (DR-002). DR-006 Amendment 1 closed the historical basis. Operator ruled Option B of [DR-013](../spec/decision-records/DR-013-noise-normalization-and-dr006-reconciliation.md) (record still proposed). | ≤ 1.0 mV rms diff | ≤ 0.6 mV rms diff | [0.6636 mV balanced AC preamp integral](comparator-decision/records/20261203-220120-c90b25da.md) at `fs`/125 °C. [Withdrawn 0.1230 mV clocked pick-off](comparator-decision/records/20261204-073421-1cec3007.md) there under the earlier calibration. The current bench still needs a clocked replay. | **Open for the whole comparator** pending decision-referred bounds for reset PMOS, regenerative PMOS and clock-shaper noise across all seven graded corners. | **Breached at 3 of 7** on the AC basis, all at 125 °C (ff 0.6009033, sf 0.6057585, fs 0.6636048 mV). Clocked stretch compliance remains open across the seven corners. |
| 3 | Decision time vs. overdrive | RATIFIED (DR-005) | ≤ 1.5 ns @ 50 mV | ≤ 0.8 ns @ 50 mV | 0.7575 ns (`fs`/125 °C) | **yes** (1.98×) | yes, but 1.06× |
| 4 | Kickback | RATIFIED (DR-002 bound; DR-004 first compliant design) | ≤ 5 mV into 1 kΩ | ≤ 2 mV | 2.7204 mV (`sf`/−40 °C) | **yes** (1.84×) | no (breached at 5 of 7 — down from 6 of 7; `ff`/125 °C now clears at 1.9604 mV) |
| 5 | Supply / power | RATIFIED (DR-015) | ≤ 750 µW avg | ≤ 500 µW avg | **463.32 µW** extracted (`ss`/−40 °C, 1.98 V); 671.64 µW schematic at the same point. 100 MHz, 50 % evaluate duty, +10 mV, 10 fF per output, 1.62–1.98 V. [§5](#5-supply--power) | **yes** (1.62× extracted; 1.12× schematic) | yes on the extracted netlist (1.08×); no on the schematic (breached at 5 of 7) |

Row 2 reports the present evidence separately from the historical ratification.
The AC preamp integral and the clocked pick-off weight noise differently, and
the clocked model omits reset PMOS, regenerative PMOS and clock-shaper noise.
[Row 2](#2-input-referred-noise) · [Operator decision](https://github.com/2AMLogic/sky130-comparator/issues/509).

---

## 1. Offset sigma

- **Status**: RATIFIED by [DR-002](../spec/decision-records/DR-002-target-spec-ratification.md) §1; the four remaining `_mm` corners and the large-N campaigns DR-002 left open were closed by [DR-005](../spec/decision-records/DR-005-full-corner-campaign.md).
- **Bounds**: target ≤ 15 mV 3σ, stretch ≤ 8 mV 3σ, input-referred, post-calibration-free.
- **Method**: `run.py offset` — a linearized pick-off statistic at a fixed early time after the evaluate edge, calibrated to an input-referred gain by an ideal-device Vindiff sweep, applied to N Monte Carlo draws at an `_mm` local-mismatch corner. Every run carries a same-seed, mismatch-disabled negative control at the plain corner, which must reproduce **stdev exactly 0**.

### Schematic-level, N=16, seed 1, 27 °C

| Corner | σ (mV) | 3σ (mV) | Negative control stdev | Record |
|---|---|---|---|---|
| `tt_mm` | 2.3027 | 6.9081 | 0 exactly | `sim/comparator-decision/records/20261121-073855-4d73da9.md` |
| `ss_mm` | 2.3962 | 7.1887 | 0 exactly | `sim/comparator-decision/records/20261121-074337-4d73da9.md` |
| `ff_mm` | 2.0463 | 6.1390 | 0 exactly | `sim/comparator-decision/records/20261121-074654-4d73da9.md` |
| `sf_mm` | 2.1357 | 6.4072 | 0 exactly | `sim/comparator-decision/records/20261121-075012-4d73da9.md` |
| `fs_mm` | 2.3863 | 7.1590 | 0 exactly | `sim/comparator-decision/records/20261121-075327-4d73da9.md` |

**The re-qualification moved every one of these figures up 27.8–31.3 %** —
`tt_mm` 1.7857 → 2.3027 mV, `ss_mm` 1.8244 → 2.3962 mV, `ff_mm` 1.5954 →
2.0463 mV, `sf_mm` 1.6706 → 2.1357 mV, `fs_mm` 1.8218 → 2.3863 mV — past the
N=16 relative standard error (≈ 18 % on a stdev) at every corner. DR-012 records the change per corner. The schematic campaign
changed the PDK and simulator together. Its largest new point estimate is
at `ss_mm`.

### Schematic-level, N=200 (the yield-fraction campaigns)

| Corner | σ (mV) | 95 % CI on σ | 3σ (mV) | Record |
|---|---|---|---|---|
| `tt_mm` | 2.3197 | [2.0918, 2.5476] | 6.9592 | `sim/comparator-decision/records/20261121-082755-4d73da9.md` |
| `ss_mm` | 2.3782 | [2.1446, 2.6119] | 7.1346 | `sim/comparator-decision/records/20261121-085613-4d73da9.md` |

At N=200, re-qualification raised schematic σ from 2.1854 to 2.3197 mV at
`tt_mm` (+6.1 %) and from 2.2353 to 2.3782 mV at `ss_mm` (+6.4 %).
On the current pins the N=16 and N=200 estimates agree within 1 % at both corners.
At `tt_mm` the N=16 estimate is 0.7 % below the N=200 estimate (2.3027 vs
2.3197 mV). At `ss_mm` it is 0.8 % above (2.3962 vs 2.3782 mV). At each
corner the smaller run uses the first 16 circuit seeds of the 200-draw run.
The larger sample reduces the approximate relative standard error of σ from
18.3 % at N=16 to 5.0 % at N=200. On the superseded pin, the `tt_mm` N=16
estimate of 1.7857 mV was 18.3 % below the N=200 estimate of 2.1854 mV.

### Post-layout (`--dut extracted`), N=16, seed 1, 27 °C — all five `_mm` corners

| Corner | Schematic σ | Post-layout σ | Ratio | 3σ post-layout | Negative-control **mean** | Record |
|---|---|---|---|---|---|---|
| `tt_mm`/27 °C | 2.3027 mV | 2.4932 mV | 1.083× | 7.4795 mV | 0.6539 mV | `sim/comparator-decision/records/20261122-123618-a22c816.md` |
| `ss_mm`/27 °C | 2.3962 mV | **2.4633 mV** | 1.028× | 7.3898 mV | **0.6610 mV** | `sim/comparator-decision/records/20261122-123619-a22c816.md` |
| **`ff_mm`/27 °C** | 2.0463 mV | **2.5202 mV** | **1.232×** | **7.5607 mV** | **0.6515 mV** | `sim/comparator-decision/records/20261122-123620-a22c816.md` |
| `sf_mm`/27 °C | 2.1357 mV | **2.5143 mV** | 1.177× | 7.5428 mV | **0.6535 mV** | `sim/comparator-decision/records/20261122-123621-a22c816.md` |
| `fs_mm`/27 °C | 2.3863 mV | **2.4651 mV** | 1.033× | 7.3954 mV | **0.6622 mV** | `sim/comparator-decision/records/20261122-123622-a22c816.md` |

Each 3σ entry comes from the bound comparison in its cited record, which
retains more precision than the displayed σ. Every corner's same-seed, mismatch-disabled negative control
reproduced **stdev exactly 0**, so all five records are `Overall: PASS` and the
deck is still isolating mismatch rather than an artifact of the extracted
fragment. Compared with the previous 0.42 µm layout, total extracted σ
increased 1.4–2.4 % (for example, 2.4446 to 2.4932 mV at `tt_mm`). The
geometry, extractor and simulation environment changed together. These
measurements cannot isolate a change in the layout contribution to σ.

The five schematic sample estimates span 2.0463–2.3962 mV (17.1 %), with
`ff_mm` lowest and `ss_mm` highest. On the extracted netlists, `ss_mm` is
lowest at 2.4633 mV, just below `fs_mm` at 2.4651 mV. The highest estimate
is 2.5202 mV at `ff_mm`. The extracted spread of 2.3 % is well within the
approximate 18.3 % relative standard error on each σ at N=16. The bound
comparison below uses the largest observed 3σ. The population ordering
remains unresolved.

At the recorded gains, the extracted-to-schematic σ ratios are **point estimates**, from 1.028×
at `ss_mm` to 1.232× at `ff_mm`. Both runs used seeds 1–16. Each schematic
13 µm input device becomes two 6.5 µm mismatch instances in the extracted
netlist. A common seed sequence alone establishes neither device-level pairing
nor the uncertainty in the ratios. Their population ordering is unresolved.

**The systematic term is essentially process-independent.** The
mismatch-disabled negative control's stdev is exactly 0 post-layout, but its
**mean** is not: 0.0000 mV on the symmetric schematic fragment, and
**0.6515–0.6622 mV** (a 1.6 % span, mean 0.6564 mV) across all five `_mm`
corners post-layout. That is a **systematic, layout-induced** offset term —
measured at all five corners and barely moved by the re-qualification
(superseded range 0.6350–0.6874 mV) — and it is a quantity this row's σ-only
bounds do not cover at any corner. The ~0.656 mV mean describes the 27 °C
fixed-time pick-off across those five process corners. At extracted `ss`/−40 °C the decision-boundary
sweep measures a different observable. The +1.8750 to +1.9531 mV bracket accounts for the wrong-polarity
decisions at +0.5 and +1 mV. At extracted `sf`/−40 °C all 16 cross-check trials
decided positive, and this report has no bisection at that corner, so the cause
is not established.

### Post-layout, N=200, seed 1, 27 °C ([#412](https://github.com/2AMLogic/sky130-comparator/issues/412))

| Corner | Mean | Post-layout σ | 3σ | One-sided 95 % upper limit on 3σ | Report |
|---|---|---|---|---|---|
| `tt_mm`/27 °C | 0.4868 mV | 2.2882 mV | 6.8646 mV | 7.49 mV | `sim/comparator-decision/records/20261214-061708-d59849e7.md` |
| `ff_mm`/27 °C | 0.4885 mV | 2.2977 mV | 6.8931 mV | 7.52 mV | `sim/comparator-decision/records/20261214-072500-ea548ea3.md` |

At `tt_mm`, the same-seed mismatch-off mean is 0.7255 mV with zero spread.
The independent 4× control has s = 8.1834 mV. The one-sided χ² limit assumes
independent Gaussian draws and a fixed 32.367273 V/V free-intercept gain.
The two-sided 95% interval for σ is [2.0838, 2.5374] mV. The N=16 extracted
anchor gave 2.4932 mV using a nearest-sample pick-off, through-zero fit and
different draw stream. The schematic N=200 estimates of 2.3197 mV (`tt_mm`)
and 2.3782 mV (`ss_mm`) omit the 0.35 µm layout’s extracted parasitics.

At `ff_mm`, the same-seed mismatch-off mean is 0.7236 mV with zero spread, and
the independent 4× control has s = 8.1974 mV. The measurement cards of the
nominal and 4× draws used the `tt` gain. Both populations were converted to
the 35.096022 V/V free-intercept slope of an interpolated `ff` sweep. The
two-sided 95% interval for σ is [2.0924, 2.5479] mV and overlaps the
`tt_mm` interval. The nominal draws are paired by seed across the two
corners.

### Post-layout, N=200 through the resumable pick-off runner ([#154](https://github.com/2AMLogic/sky130-comparator/issues/154))

Two corners have N=200 on this row's own pick-off fit, each run under an
operator ruling: `tt_mm`/27 °C (2026-12-21) and `ff_mm`/27 °C (2026-12-22,
round `20261222-r47`, option `a`). `ff_mm` was selected because its N=16
post-layout anchor is the largest of the five (7.5607 mV 3σ) and the closest
to the 8 mV stretch figure, which is where the calibration sensitivity below
matters most. It is an experimental anchor; its selection does not establish
`ff_mm` as the binding corner. Both ran with `run.py offset --resume-dir` as
serial `repo-script` batch jobs on the route of #127 and keep this row's
methodology — the fixed-time pick-off, the zero-intercept ideal-device gain
fit and the same-seed mismatch-disabled negative control — so they are the
like-for-like larger-sample counterparts of the N=16 post-layout anchors
above. The other three `_mm` corners have no ruling and remain at N=16.

| Corner | Gain | Mean | Post-layout σ | 95 % CI on σ (Wald) | 3σ [same CI] | Negative-control mean / stdev | Record |
|---|---|---|---|---|---|---|---|
| `tt_mm`/27 °C | 35.9676 V/V | 0.4731 mV | 2.2166 mV | [1.9988, 2.4344] mV | 6.6498 mV [5.9965, 7.3031] mV | 0.6539 mV / 0 exactly | `sim/comparator-decision/records/20261222-082236-c0e772d3.md` |
| `ff_mm`/27 °C | 39.1475 V/V | 0.4682 mV | 2.2233 mV | [2.0048, 2.4417] mV | 6.6698 mV [6.0145, 7.3251] mV | 0.6515 mV / 0 exactly | `sim/comparator-decision/records/20261222-101211-4004b412.md` |

At each corner the N=200 draws use seeds 1–200. The negative control
repeats them at that corner's plain process corner, `tt` for `tt_mm` and
`ff` for `ff_mm`, and gave one identical pick-off value on all 200 draws at
both.

**Integrity of the `ff_mm` campaign across its stop and resume.** The
`tt_mm` campaign finished inside its first chunk. The `ff_mm` campaign was
deliberately split: its first job stopped on a deck budget after 202 of 404
decks (4 gain-calibration and 198 mismatch draws) and wrote no record, and
its second job resumed from the first job's persisted decks with the
identical arguments and wrote the record. No deck was dropped or repeated:
the 202 persisted deck files are byte-identical in both jobs' collected
scratch, and the committed log of each of those decks equals the log the
first job persisted. The final sample is 4 calibration decks, 200 mismatch
draws at seeds 1–200 and 200 negative-control draws at seeds 1–200, each
checked against the header of its committed log.

**Confidence-interval methodology.** Each record names a Wald interval on the
population stdev (N divisor): s × (1 ± 1.96/√(2(N−1))). It assumes the draws
are independent and Gaussian, that the normal approximation to the sampling
distribution of s holds at N=200, and that the calibration gain is exact.
The committed ngspice logs identify the seeds and completed decks, but
contain no per-draw pick-off voltages to verify the distribution shape. The
interval describes sampling uncertainty for one seed schedule at one PVT
point. The append-only corrections for
[`tt_mm`](comparator-decision/records/20261222-082236-c0e772d3.md) and
[`ff_mm`](comparator-decision/records/20261222-101211-4004b412.md) withdraw
the original records' production-yield inference. The campaigns supply
neither a production-yield pass criterion nor a confidence bound on a pass
fraction, and the two PVT points cannot rank corners.

**Against the N=16 post-layout anchor at `tt_mm`.** The earlier
`20261122-123618-a22c816.md` record reports σ = 2.4932 mV and mean =
0.1430 mV for seeds 1–16. Both records identify the same DUT snapshot hash,
PDK, simulator, pick-off method and fitted gain. The common seed schedule
supports a like-for-like comparison of the recorded aggregates. The
committed logs omit pick-off voltages, so exact reproduction of the first
16 draws within the N=200 run remains unverified. The N=16 estimate is
12.5 % above the N=200 estimate, inside the N=16 relative standard error
of about 18.3 %, and just above the N=200 interval's upper limit (2.4344 mV).
The larger sample lowers the relative standard error to 5.0 % and moves
3σ from 7.4795 to 6.6498 mV.

**Against the N=16 post-layout anchor at `ff_mm`.** The
`20261122-123620-a22c816.md` record reports σ = 2.5202 mV and mean =
0.1345 mV for seeds 1–16. It names the same DUT snapshot hash, PDK and
simulator, the same fitted gain (39.1475 V/V from the same four calibration
pick-offs) and the same control mean (0.6515 mV). As at `tt_mm`, the
committed logs omit pick-off voltages, so exact reproduction of the first 16
draws within the N=200 run is unverified. The N=16 estimate is 13.3 % above
the N=200 estimate, inside the N=16 relative standard error of about 18.3 %,
and above the N=200 interval's upper limit (2.4417 mV). The larger sample
lowers the relative standard error to 5.0 % and moves 3σ from 7.5607 to
6.6698 mV, 0.89 mV below the largest N=16 3σ on this row.

**Against the schematic N=200 record at `tt_mm`.** `20261121-082755-4d73da9.md` gives
2.3197 mV [2.0918, 2.5476] with the same pick-off time, fit and
seed schedule. The post-layout estimate is 4.4 % lower (0.956×) and the two
intervals overlap. At N=16 the same pair reads the other way, post-layout
1.083× schematic. Neither ratio is resolved. The schematic DUT omits the
0.35 µm layout's extracted parasitics, its symmetric fragment has a zero
control mean where the extracted control mean is 0.6539 mV, and each
schematic 13 µm input device is two 6.5 µm mismatch instances in the
extracted netlist, so a shared seed sequence does not pair draws device for
device.

**`ff_mm` has no schematic N=200 counterpart.** The schematic N=200 records
are `tt_mm` and `ss_mm` only, so this corner's schematic reference is the
N=16 `ff_mm` record, `20261121-074654-4d73da9.md`, at 2.0463 mV. The
post-layout N=200 estimate is 8.6 % above it (1.086×). Sample size and DUT
both differ there, so that ratio is neither a matched comparison like the
`tt_mm` pair above nor a resolved layout effect.

**Against the #412 record at the same corner.** At `tt_mm`,
`20261214-061708-d59849e7.md` gives 2.2882 mV with the N−1 divisor. On that
basis the `tt_mm` record gives 2.2222 mV, 2.9 % lower, and the intervals overlap
([2.0838, 2.5374] mV there). The two are not one measurement repeated. Both
read 5.75 ns, but #412 interpolated the output and referred its draws to a
free-intercept gain of 32.367 V/V from a different draw stream, while the
pick-off runner takes the nearest sample and a through-zero gain of
35.9676 V/V from its `seed + i` stream. At `ff_mm`, `20261214-072500-ea548ea3.md`
gives 2.2977 mV with the N−1 divisor and the interval [2.0924, 2.5479] mV.
On that basis the `ff_mm` record gives 2.2288 mV, 3.0 % lower, and the
intervals overlap. The differences are the same as at `tt_mm`: #412
interpolated the output and referred its draws to a free-intercept gain of
35.096 V/V, while the pick-off runner takes the nearest sample with a
through-zero gain of 39.1475 V/V.
Both name seeds 1–200, but #412 drew them from its own `klt sim` request
decks, so a shared seed range does not establish paired draws. The two
mismatch-off readings agree to 0.4 % at the output (25.395 against
25.504 mV) and differ input-referred (0.7236 against 0.6515 mV) with the
gain convention.

**Calibration sensitivity.** At `tt_mm` the extracted zero-input control
reads 23.52 mV at the pick-off, so the input-referred spread depends on how
gain is estimated, as the verdict below states for N=16. Referring these same
draws to the free-intercept slope of the four calibration points (32.4703 V/V)
gives σ = 2.4554 mV and 3σ = 7.3661 mV [6.6424, 8.0897] mV: the point
estimate still clears the 8 mV stretch and the upper interval limit crosses
it. With the nearest one-sided slope (33.3602 V/V, the +1 mV point against
the control) 3σ is 7.1696 mV [6.4652, 7.8739] mV.

At `ff_mm` the zero-input control reads 25.50 mV. Referring the same draws
to the free-intercept slope of the four calibration points (35.3144 V/V)
gives σ = 2.4646 mV and 3σ = 7.3937 mV [6.6673, 8.1201] mV: as at `tt_mm`,
the point estimate clears the 8 mV stretch and the upper interval limit
crosses it. With the nearest one-sided slope (36.4308 V/V, the +1 mV point
against the control) 3σ is 7.1672 mV [6.4630, 7.8713] mV. Both records'
figures are the through-zero ones. The recalculated figures are a stated
sensitivity; no bound changes.

### Which gain refers the spread to the input ([#504](https://github.com/2AMLogic/sky130-comparator/issues/504); [DR-014](../spec/decision-records/DR-014-zero-overdrive-offset-gain.md) proposed)

Every figure above divides each draw's pick-off by **one** gain: a
zero-intercept least-squares slope through four ideal-device points at +1,
+2, +5 and +10 mV (39.1475 V/V at `ff_mm`). That fit assumes the ideal
device's pick-off at zero input is 0. On the extracted DUT it is not — it is
the systematic term above, 0.6515–0.6622 mV input-referred at the records'
gain, or 20.56–26.43 mV at the pick-off against a +1 mV calibration output
of 49.25–63.98 mV — and consecutive secants of the
same calibration decrease at every corner (36.43 → 36.34 → 35.99 →
34.74 V/V at `ff_mm`). A zero-intercept line through such a curve absorbs
the intercept into its slope: 3.53 V/V of `ff_mm`'s 39.1475 V/V is that
leakage (y₀ · Σx/Σx²), and the fitted gain exceeds each measured secant.
Using the 0 → +1 mV secant increases the recorded input-referred σ by
**7.5–8.3 %** across the five corners. Removing the constant shifts the mean.
The gain sets the scale of the spread.

**The appropriate gain is the slope of the ideal-device transfer at the
input the draws were taken at.** An input-referred offset is
`f⁻¹(pick-off)` for the ideal-device pick-off transfer *f* (Vindiff →
v(OUTP) − v(OUTN) at evaluate_start + 0.65 ns); linearised about zero it is
`(pick-off − f(0)) / f'(0)`, so the spread is `σ(pick-off) / f'(0)`. The
proposed convention estimates this local gain using the nearest measured secant,

> **G₀ = [f(+1 mV) − f(0)] / 1 mV**

with `f(0)` the mismatch-disabled control's pick-off at Vindiff = 0 — the
**measured** endpoint (the negative-control mean × the record's gain),
neither assumed zero nor fitted — **input range 0 to +1 mV**, pick-off at
**evaluate_start + 0.65 ns** taken as the transient sample **nearest** that
instant on each deck's time axis (no interpolation; DR-014 Decision 1), and no
intercept assumption beyond that measurement (its four-decimal print moves G₀ by ±0.002 V/V and 3σ by
±0.0004 mV). Scope: **27 °C and 1.8 V**, the only condition at which f(0) was
measured.

**What the calibration resolves.** The five samples at 0, +1, +2, +5
and +10 mV rule out a single straight line at archive precision. At
`ff_mm` the residuals of a free-intercept line through all five are
−1.31, −0.31, +0.59, +2.24 and −1.21 mV, against ≤ 0.002 mV of print
rounding. The samples determine average slopes between endpoints. The
derivative at zero depends on how the transfer varies between them. For
example, the quadratic through 0, +1 and +2 mV has tangent
`G_quad = [−3f(0) + 4f(h) − f(2h)] / (2h)`, with `h = 1 mV`. This
interpolation gives 36.4762 V/V at `ff_mm`, compared with 36.4302 V/V
for G₀. Other smooth curves through the same samples can have different
tangents. The difference between these estimates supplies no bound on
linearisation error.

Using G₀ for draws of either polarity assumes the positive secant also
represents the transfer near zero on the negative side. The archive has
no negative-input calibration, so it supplies no error bound there. One
ideal-device deck at −1 mV per corner would measure the opposite secant,
`[f(0) − f(−h)] / h`, and give a centered estimate
`[f(h) − f(−h)] / (2h)`. Comparing secants tests the convention at the
1 mV scale. Even equal secants leave the one-sided derivatives at zero
undetermined. At `ff_mm` the endpoint-subtracted draws span −4.85 to
+5.86 mV on the G₀ scale. A physical threshold margin would require
validation across that range on both polarities or a decision sweep on
each mismatch draw.

**Gain candidates and calibrated 3σ**, re-derived from each record's
printed calibration pairs, positive-control stdev and negative-control mean
by [`offset-gain-calibration.py`](comparator-decision/offset-gain-calibration.py)
(stdlib, writes nothing, runs no ngspice;
`sim/tests/test_offset_gain_calibration.py` holds this section to its
output). G_to reproduces the records' zero-intercept fit to four decimals.
G_0 is the proposed secant. G_free fits a line with a free intercept over
+1…+10 mV. G_quad is the quadratic tangent estimate above.

| Corner | Record | G_to (V/V) | G_0 (V/V) | G_free (V/V) | G_quad (V/V) | 3σ(G_to) mV | 3σ(G_0) mV | 3σ(G_free) mV | 3σ(G_quad) mV |
|---|---|---|---|---|---|---|---|---|---|
| `tt_mm`/27 °C | `sim/comparator-decision/records/20261122-123618-a22c816.md` | 35.9676 | 33.3586 | 32.4703 | 33.3933 | 7.4795 | **8.0645** | 8.2851 | 8.0561 |
| `ss_mm`/27 °C | `sim/comparator-decision/records/20261122-123619-a22c816.md` | 31.8486 | 29.4079 | 28.7570 | 29.4325 | 7.3898 | **8.0031** | 8.1842 | 7.9964 |
| `ff_mm`/27 °C | `sim/comparator-decision/records/20261122-123620-a22c816.md` | 39.1475 | 36.4302 | 35.3143 | 36.4762 | 7.5607 | **8.1246** | 8.3813 | 8.1144 |
| `sf_mm`/27 °C | `sim/comparator-decision/records/20261122-123621-a22c816.md` | 40.4416 | 37.5469 | 36.4986 | 37.5901 | 7.5428 | **8.1243** | 8.3577 | 8.1150 |
| `fs_mm`/27 °C | `sim/comparator-decision/records/20261122-123622-a22c816.md` | 31.0455 | 28.6923 | 28.0151 | 28.7181 | 7.3954 | **8.0020** | 8.1954 | 7.9948 |

The 3σ(G_to) column is 3 × the record's six-significant-figure
positive-control stdev, which is why `tt_mm` reads 7.4795 here where the
table above's 3 × 2.4932 reads 7.4796.

**Sampling interval.** 95 % central interval on 3σ from the exact
chi-squared pivot `N·s_p²/σ² ~ χ²(N−1)`: **N = 16** draws (seed 1, 27 °C),
ν = 15, s_p the record's **population** stdev (`statistics.pstdev`, N
denominator) re-expressed at each gain, giving **[0.7629, 1.5984] × s_p**;
the one-sided 95 % upper bound is 1.4844 × s_p. Assumes the 16 draws are
independent (distinct seeds) and Gaussian (many small independent mismatch
terms aggregating). Each interval holds its gain fixed and covers only
finite-draw uncertainty. The archive supplies no numerical bound on linearisation error. The records' own N ≥ 100
convention (Wald, `s·(1 ± 1.96/√(2(N−1)))`) would read [0.642, 1.358] at
this N and is not used; DR-002's "top of its 18.3 % band" is ± 1 SE, not a
95 % interval. The last column tests H₀ (3σ ≤ 8 mV) against 3σ > 8 mV.
At the null boundary, the one-sided p-value is the chance of observing a
spread at least this large, `Pr[χ²(N−1) ≥ N·(3s_p/8 mV)²]`.

| Corner | 95 % CI on 3σ(G_to) mV | 95 % CI on 3σ(G_0) mV | 95 % CI on 3σ(G_free) mV | 95 % CI on 3σ(G_quad) mV | one-sided 95 % upper on 3σ(G_0) mV | one-sided p-value (H₀: 3σ ≤ 8 mV) at G_0 |
|---|---|---|---|---|---|---|
| `tt_mm`/27 °C | [5.7064, 11.9556] | [6.1527, 12.8907] | [6.3210, 13.2433] | [6.1462, 12.8773] | 11.9713 | 0.3651 |
| `ss_mm`/27 °C | [5.6379, 11.8122] | [6.1058, 12.7925] | [6.2440, 13.0821] | [6.1007, 12.7819] | 11.8801 | 0.3812 |
| `ff_mm`/27 °C | [5.7683, 12.0853] | [6.1985, 12.9868] | [6.3944, 13.3971] | [6.1907, 12.9704] | 12.0605 | 0.3495 |
| `sf_mm`/27 °C | [5.7547, 12.0568] | [6.1983, 12.9863] | [6.3763, 13.3593] | [6.1912, 12.9714] | 12.0601 | 0.3495 |
| `fs_mm`/27 °C | [5.6422, 11.8212] | [6.1050, 12.7908] | [6.2525, 13.1000] | [6.0995, 12.7793] | 11.8785 | 0.3815 |

**Fit sensitivity and finite-draw uncertainty are separate quantities.**
Changing gain scales the point estimate and its interval together. Switching
from G_to to G_0 raises 3σ by 7.5–8.3 % and moves all five point estimates
above 8 mV. Switching from G_0 to G_free raises them a further 2.3–3.2 %.
Even the choice of *near-zero* estimate matters. With G_quad, `ss_mm` moves
from 8.0031 to **7.9964 mV** and `fs_mm` from 8.0020 to **7.9948 mV**.
The other three remain above 8 mV. More draws narrow the sampling interval
(from −24 %/+60 % at N=16 to about −9 %/+11 % at N=200). They cannot
resolve the choice of gain. A one-sided 95 % lower bound above 8 mV at
one prespecified corner would establish a breach. Holding the present
unrounded G₀ estimate fixed gives the first p < 0.05 at **5,498 draws for
`ff_mm`** and **21,715,690 for `fs_mm`**. Required N grows approximately as
the inverse square of the fractional excess. Future draws can change the
estimate. Searching five corners for a breach requires accounting for the
five tests. To declare the stretch met, every corner's one-sided 95 % upper
bound must be at or below 8 mV.

**Removing the endpoint.** At G₀ the fixed-time pick-off at zero input reads 0.7001–0.7165 mV
(from 0.6515–0.6622 mV at G_to), and the 16 draws' mean less that endpoint
is −0.56 to −0.54 mV. Its estimated standard error is
`s_p/√(N−1)` (sample stdev divided by √N), or 0.69–0.70 mV. Each observed
mean lies within 0.81 standard errors of zero. This
endpoint sets the reference for the random-spread analysis. DR-007 uses
the polarity-flip input measured separately by `offset-bisect`.

| Corner | zero-input endpoint y0 (mV at the pick-off) | y0 at G_0 (mV input) | draws' mean less y0, at G_0 (mV) | SE of that mean (mV) |
|---|---|---|---|---|
| `tt_mm`/27 °C | 23.5192 | 0.7050 | -0.5509 | 0.6941 |
| `ss_mm`/27 °C | 21.0519 | 0.7159 | -0.5436 | 0.6888 |
| `ff_mm`/27 °C | 25.5046 | 0.7001 | -0.5556 | 0.6993 |
| `sf_mm`/27 °C | 26.4286 | 0.7039 | -0.5480 | 0.6992 |
| `fs_mm`/27 °C | 20.5583 | 0.7165 | -0.5517 | 0.6887 |

**Matched schematic comparison at N=16.** The schematic-side records carry the same
zero-intercept convention on transfers that also bend — concave at
`tt_mm`/`ss_mm`/`fs_mm`, expansive above 5 mV at `ff_mm`/`sf_mm`
(`ff_mm`: 59.19 → 59.36 → 60.67 → 71.88 V/V) — with an endpoint of exactly
0, so there the fit is pulled by curvature alone and in both directions.
At their own 0 → +1 mV secants, the schematic estimates span
6.5433–6.7008 mV (worst sample stretch margin 8/6.7008 = 1.19× at
`ff_mm`). The matched extracted/schematic ratios span **1.20–1.23×**.

| Corner | Record | G_to (V/V) | G_0 (V/V) | 3σ(G_to) mV | 3σ(G_0) mV | post-layout ÷ schematic at G_to | post-layout ÷ schematic at G_0 |
|---|---|---|---|---|---|---|---|
| `tt_mm`/27 °C | `sim/comparator-decision/records/20261121-073855-4d73da9.md` | 64.4571 | 68.0505 | 6.9081 | 6.5433 | 1.083× | 1.232× |
| `ss_mm`/27 °C | `sim/comparator-decision/records/20261121-074337-4d73da9.md` | 53.9583 | 58.1804 | 7.1887 | 6.6670 | 1.028× | 1.200× |
| `ff_mm`/27 °C | `sim/comparator-decision/records/20261121-074654-4d73da9.md` | 64.6023 | 59.1861 | 6.1390 | 6.7008 | 1.232× | 1.212× |
| `sf_mm`/27 °C | `sim/comparator-decision/records/20261121-075012-4d73da9.md` | 66.0462 | 63.9151 | 6.4072 | 6.6208 | 1.177× | 1.227× |
| `fs_mm`/27 °C | `sim/comparator-decision/records/20261121-075327-4d73da9.md` | 61.0786 | 66.7762 | 7.1590 | 6.5482 | 1.033× | 1.222× |

(G_to in this table is recomputed from the printed pairs and can differ
from the record's printed gain by one unit in the fourth decimal:
`ss_mm` 53.9583 here, 53.9582 in the record and the table further above.)

The gain choice accounts for much of the corner dependence in the recorded
ratios. The five N=16 pairs are recalculated above. Applying the convention
to the two schematic N=200 records, adopting it for the row's layout
comparison, and reconciling DR-012 are tracked in
[#516](https://github.com/2AMLogic/sky130-comparator/issues/516). `offset.py`
still reports G_to; making it report G_0 and calibrate below 0 mV re-mints
the T1 item-9 attestation and is tracked as
[#515](https://github.com/2AMLogic/sky130-comparator/issues/515). The
records are append-only and are not rewritten: this section re-reads them.

### The decision-referred systematic offset ([#66](https://github.com/2AMLogic/sky130-comparator/issues/66), DR-007)

The `offset-bisect` sub-command measures the mismatch-disabled decision
boundary separately on the schematic and extracted DUTs. DR-007 proposes a
companion row for this systematic term. Its bounds await ratification.

| Corner | Provenance | Decision flip | Reading | Record |
|---|---|---|---|---|
| `tt`/27 °C | schematic | **+0.0391 mV** | both edge brackets [+0.0000, +0.0781] | `sim/comparator-decision/records/20261121-080004-4d73da9.md` |
| `ss`/−40 °C | schematic | **no single flip** | measured NON-DECISION band [−0.8203, +0.8203] mV, width 1.6406 mV — an offset is not the right model at this corner | `sim/comparator-decision/records/20261121-080454-4d73da9.md` |
| `tt`/27 °C | post-layout | **−0.0391 mV** | both edge brackets [−0.0781, +0.0000] | `sim/comparator-decision/records/20261122-123623-a22c816.md` |
| `ss`/−40 °C | post-layout | **+1.9141 mV** | both edge brackets [+1.8750, +1.9531] | `sim/comparator-decision/records/20261122-123624-a22c816.md` |

At `tt`/27 °C the two midpoint estimates have opposite signs and their
brackets meet at zero. At `ss`/−40 °C the schematic has a non-decision band.
The extracted +1.9141 mV flip is the total decision boundary for that DUT.
With no single schematic flip at this corner, the pair cannot isolate a
layout-only shift. DR-012 records the movement past the stated tolerance.

### Verdict and caveats

- **The linearized pick-off meets the 15 mV target** at the five extracted
  process corners at 1.8 V and 27 °C. The largest N=16 sample 3σ is
  7.5607 mV at the recorded gain, **8.1246 mV** at G₀, and 8.3813 mV at
  G_free (all `ff_mm`). Across the four tested gains the largest upper
  endpoint of a per-corner central 95 % sampling interval is 13.3971 mV
  (1.12× margin). Each interval conditions on independent Gaussian draws
  and a fixed gain. It omits transfer calibration error. On the schematic,
  the largest recorded-gain result is 7.1887 mV at `ss_mm`, N=16
  (using the six-significant-figure stdev). The N=200 maximum is
  7.1346 mV at the same corner.
- **The 8 mV stretch remains unresolved at N=16.** All five point estimates
  clear 8 mV at the records' gain (7.39–7.56 mV, worst case 1.06×). All five
  exceed it under the proposed 0 → +1 mV secant convention with
  nearest-sample selection (8.0020–8.1246 mV, 0.025–1.56 % over). How far
  G₀ moves under another sampling rule is unmeasured on every extracted
  corner, so none of the five exceedances is established independently of
  the rule (below). They also exceed it at G_free (8.18–8.38 mV). With the quadratic tangent, three exceed it
  and two clear it (`ss_mm` 7.9964 mV and `fs_mm` 7.9948 mV). The 95 %
  interval **straddles 8 mV at every corner under every calibration** ([6.1985, 12.9868] mV at `ff_mm`, G_0), so
  the population disposition stays open. One-sided p-values for a breach
  range from 0.3495 to 0.3815 at G_0 and 0.5036 to 0.5521 at G_to.
  **The published "stretch met
  (1.06×)" used a gain 7.5–8.3 % above the measured secant.
  Re-opening the stretch disposition is PROPOSED in
  [DR-014](../spec/decision-records/DR-014-zero-overdrive-offset-gain.md),
  which changes no bound and takes effect only on operator ratification.**
  Until then the records' reading is the disposition of record, and both
  readings are shown.
- **N=200 narrows this at two corners.** On the pick-off runner's draws at
  `tt_mm` and `ff_mm`, the near-zero secant gives 7.1696 and 7.1672 mV with
  95 % Wald upper limits of 7.8739 and 7.8713 mV, both below 8 mV (see
  "Calibration sensitivity" above). The free-intercept upper limits cross
  8 mV. The other three corners have N=16 only, so the five-corner stretch
  decision stays open.
- **Sampling-rule sensitivity.** Every G₀ figure uses the nearest transient
  sample. The only comparison with an interpolated pick-off is schematic, at
  TT: it moves the four-point gain by 0.6 % (64.4571 → 64.0527 V/V) and the
  single +1 mV output, G₀'s numerator there, by 0.82 % (68.0505 →
  67.4944 mV). Extracted G₀ also subtracts a separately simulated f(0) of
  20.6–26.4 mV, a term that is zero on the schematic. Neither figure
  therefore bounds the extracted sensitivity.
- **Temperature and supply.** G₀ applies at **27 °C and 1.8 V only**, where
  f(0) was measured. It is not carried to any other PVT point.
- **The sibling blocks measure offset at the decision.**
  [gf180-comparator](https://github.com/2AMLogic/gf180-comparator/blob/79b3eed69f25deb3cb3c749dd447e02aae3f857e/sim/comparator-offset-tran/README.md)
  (whole-comparator transient Monte Carlo, N=200, 45 PVT points, simulated
  3σ 2.808–3.515 mV) and
  [sg13g2-comparator](https://github.com/2AMLogic/sg13g2-comparator/blob/a6be1c2a060075e60f0742923c67d20b52102b05/sim/comparator-offset-transient-mc/README.md)
  (33-level input staircase per draw, N=60, 45 points, 3σ 7.456–10.537 mV,
  stretch not met at 27 of 45) read the input at which each draw's decision
  flips, so neither needs a gain. This row keeps the fixed-time pick-off
  because DR-002 ratified it on that statistic and the committed records
  hold it. The proxy has not been validated against decision thresholds. A
  per-draw decision campaign on this block would be the stronger measurement
  and would remove the gain choice.
- **At N=200** the one-sided 95% upper limits on 3σ are 7.4854 mV at
  `tt_mm` and 7.5164 mV at `ff_mm` (both at 27 °C). Both limits are below
  the 15 mV target and the 8 mV stretch bound.
- **The pick-off runner's N=200 records** give 3σ = 6.6498 mV at `tt_mm` and
  6.6698 mV at `ff_mm`, with two-sided 95 % Wald upper limits of 7.3031 and
  7.3251 mV on their through-zero gains. Referred to a free-intercept gain,
  the same draws give upper limits of 8.0897 and 8.1201 mV, which cross the
  stretch figure. Stretch clearance at both corners therefore depends on the
  calibration even at N=200, as it does at N=16.
- **Post-layout coverage is 5 of 5 `_mm` corners** (all at 27 °C, #80). What
  remains open on this row is **sample size, not corner count**: N=200 covers
  `tt_mm` and `ff_mm` (#412), and both on the pick-off fit (#154); the other
  three corners have N=16 only, where no corner-to-corner difference is
  resolved.
- **Row 1 grades random spread.** The zero-input pick-off provides its
  reference at all five corners. DR-007 separately addresses the decision flip
  measured by `offset-bisect` (−0.0391/+1.9141 mV at the two bisected
  corners). See [#66](https://github.com/2AMLogic/sky130-comparator/issues/66).
- The pick-off gain falls at every corner — 64.4571 → 35.9676 V/V (1.793×) at
  `tt_mm`, and 1.633×–1.968× across the five (`ff_mm` 64.6023 → 39.1475,
  `sf_mm` 66.0461 → 40.4416, `ss_mm` 53.9582 → 31.8486, `fs_mm` 61.0786 →
  31.0455). These are the records’ zero-intercept gains. The five ratios above
  compare the input-referred spreads obtained with that calibration.

---

## 2. Input-referred noise

- **Status**: bounds RATIFIED by [DR-002](../spec/decision-records/DR-002-target-spec-ratification.md) §2. Compliance basis RE-OPENED by [DR-006](../spec/decision-records/DR-006-post-layout-noise-headroom-reopened.md) (2026-09-25), then **the target-bound basis RE-CLOSED by that record's Amendment 1** (2026-09-26, issue #83). [DR-013](../spec/decision-records/DR-013-noise-normalization-and-dr006-reconciliation.md) (2026-12-03, issue #503; status **proposed** until the key reviews complete; operator ruled Option B on 2026-12-25) reconciles the AC and clocked normalizations, updates the AC stretch breach count from 4 of 7 to **3 of 7** (the three 125 °C corners), corrects the pick-off bootstrap interval label to **central 90 %**, and reopens whole-comparator target closure (Option B) pending decision-referred bounds on regenerative PMOS, reset PMOS and clock-shaper noise.
- **Bounds**: target ≤ 1.0 mV rms differential, stretch ≤ 0.6 mV rms differential. **Unchanged** — neither DR-006 nor DR-013 relaxes any bound.
- **AC noise convention**: ngspice `inoise_total`, output noise referred to the balanced differential input through the gain at each frequency, integrated 1 kHz–1 GHz, on the loop-broken preamp without the decision-stage gate load. It is not the reset-loaded output-noise/passband-gain convention of the GF180 sibling.
- **Two methods, deliberately**: `run.py noise` is an AC `.noise` analysis on a loop-broken preamp sub-model using balanced `+0.5 / -0.5` differential drive (`Vdiff` AC 1 around `VCM = 0.9 V`, `noise v(outp1,outn1) Vdiff`, no extra √2 factor). It integrates the preamp noise spectrum from 1 kHz to 1 GHz at static bias. The clocked sampling aperture weights that spectrum differently. `run.py noise-tran` is a clocked transient-noise Monte Carlo (ngspice has no device-noise transient, so equal independent per-side `TRNOISE` sources calibrated to `diff / √2` inject the preamp and steering-pair+tail AC anchors into the full clocked evaluate trajectory, **omitting** cross-coupled regenerative PMOS, reset PMOS, and clock-shaper device noise).

### Loop-broken AC preamp noise — all seven graded corners post-layout (balanced-drive replays, #503)

| Corner | Schematic AC (KLT, mV rms) | Post-layout (AC, balanced) | Extracted / schematic | vs. ≤ 1.0 mV target | vs. ≤ 0.6 mV stretch (pre-rounding) | Post-layout record (provenance reissue of replay) |
|---|---|---|---|---|---|---|
| `sf`/−40 °C | 0.3012227 | 0.3454 mV rms (0.345431 mV) | 1.147× | 2.89× | clears | `sim/comparator-decision/records/20261203-220118-c90b25da.md` |
| `ss`/−40 °C | 0.3289585 | 0.3831 mV rms (0.383129 mV) | 1.165× | 2.61× | clears | `sim/comparator-decision/records/20261203-220115-c90b25da.md` |
| `fs`/−40 °C | 0.3296845 | 0.3844 mV rms (0.384398 mV) | 1.166× | 2.60× | clears | `sim/comparator-decision/records/20261203-220119-c90b25da.md` |
| `tt`/27 °C | 0.4033674 | 0.4640 mV rms (0.464047 mV) | 1.150× | 2.15× | **clears** (was breached under √2) | `sim/comparator-decision/records/20261203-220114-c90b25da.md` |
| `ff`/125 °C | 0.5244829 | 0.6009 mV rms (0.600903 mV) | 1.146× | 1.66× | **breached** | `sim/comparator-decision/records/20261203-220116-c90b25da.md` |
| `sf`/125 °C | 0.5289780 | 0.6058 mV rms (0.605758 mV) | 1.145× | 1.65× | **breached** | `sim/comparator-decision/records/20261203-220117-c90b25da.md` |
| `fs`/125 °C | 0.5696999 | **0.6636 mV rms** (0.663605 mV) | 1.165× | **1.51×** | **breached** | `sim/comparator-decision/records/20261203-220120-c90b25da.md` |

The KLT report measures all seven balanced-drive schematic PVT points.
Its largest graded `inoise_diff_mv` is 0.5696999 mV at `fs`/125 °C.
The standalone runner has one schematic AC record at `tt`/27 °C
(`0.4033674 mV`, `sim/comparator-decision/records/20261203-220113-c90b25da.md`).
The ratios above use the KLT schematic values. [KLT schematic AC report](comparator-decision/klt-t1/report-noise.json).

The eight standalone balanced-drive replays used sky130A `f6eeac7` and
ngspice-47. The cited reissues correct their provenance to deterministic
small-signal integration and carry the original decks and logs. Compared
against the raw unscaled `inoise_total` values in the archived November
`Vinp`-only logs (`20261122-08*-0e27f80/noise.log`), `onoise_total` is
identical to 7 significant figures at every corner, schematic `tt`/27 °C
`inoise_total` is identical (`0.4033674 mV`, 0.000% discrepancy), and the
integrated input RMS of the asymmetric extracted preamp rises by +0.14 % to +0.18 % under balanced
drive (`tt` 0.463345 → 0.464047 mV; `ff`/125 °C 0.600022 → 0.600903 mV;
`sf`/125 °C 0.604900 → 0.605758 mV; `fs`/125 °C 0.662694 → 0.663605 mV).
Graded before rounding, **3 of 7** extracted corners breach the ≤ 0.6 mV
stretch under both unscaled `Vinp`-only and balanced drive (`ff`/125 °C,
`sf`/125 °C, `fs`/125 °C), down from the historical **4 of 7** caused by the
extra √2 factor pulling `tt`/27 °C above 0.6 mV.

The 1 GHz upper edge fixes this historical screen. At extracted ff/125 °C
the input integral moves from 0.2734 to 2.0934 mV when the upper edge moves
from 250 MHz to 16 GHz. The 3-of-7 count applies to the stated band. The
decision aperture requires its own noise measurement. [Bandwidth diagnostic](../spec/decision-records/DR-013-noise-normalization-and-dr006-reconciliation.md#decision-proposed).

### Clocked transient noise (`noise-tran`, modeled preamp, steering pair and tail)

Every pick-off interval below is a **central 90 % bootstrap interval** (sorted
order statistics 50 and 950 of 1,000 resamples — historical records below
printed the label "95% CI" for those same 50th/950th percentiles). Statistic
(b) (decision-transition cross-check) is reported separately in its own column.
Only the historical closure case at extracted `fs`/125 °C has been re-run under the
per-side `diff / √2` scaling with the superseded adaptive-grid calibration (`#503`); the other nine
rows are **historical pre-reconciliation** measurements whose per-side
injections used the full differential RMS on each side.

| Corner | Provenance & calibration | σ pick-off (mV) | Central 90 % bootstrap interval (50th/950th of 1,000) | N (pick-off) | Decision-transition cross-check (statistic (b)) | Record |
|---|---|---|---|---|---|---|
| **`fs`/125 °C** | **post-layout (superseded calibration, #503)** | **0.1230** | [0.0983, 0.1427] | 32 | Width unmeasurable with a free midpoint. Historical zero-midpoint estimate 0.0802 mV (4 trials/sign/point) | `sim/comparator-decision/records/20261204-000510-ba5e207b.md` |
| `tt`/27 °C | schematic *(historical, pre-#503 √2× injection)* | 0.1457 | [0.1322, 0.1585] | 128 | 0.1401 mV — agrees (64 seeds/point) | `sim/comparator-decision/records/20261121-091933-4d73da9.md` |
| `ss`/−40 °C | schematic *(historical, pre-#503 √2× injection)* | 0.1292 | [0.1144, 0.1416] | 128 | not measurable (overdrives below the corner's resolvable floor) | `sim/comparator-decision/records/20261121-094511-4d73da9.md` |
| `ff`/125 °C | schematic *(historical, pre-#503 √2× injection)* | 0.1554 | [0.1410, 0.1688] | 128 | 0.1693 mV — agrees (64 seeds/point) | `sim/comparator-decision/records/20261121-100659-4d73da9.md` |
| `tt`/27 °C | post-layout *(historical, pre-#503 √2× injection)* | 0.1420 | [0.1231, 0.1596] | 64 | 0.2311 mV with a free midpoint (approximate 95% profile interval 0.1513–0.4524 mV, 16 trials/sign/point) | `sim/comparator-decision/records/20261122-123625-a22c816.md` |
| `ss`/−40 °C | post-layout *(historical, pre-#503 √2× injection)* | 0.1051 | [0.0766, 0.1252] | 32 | not measurable (every pair degenerate — resolvable-overdrive floor) | `sim/comparator-decision/records/20261122-123626-a22c816.md` |
| `ff`/125 °C | post-layout *(historical, pre-#503 √2× injection)* | 0.1560 | [0.1205, 0.1810] | 32 | Historical zero-midpoint estimate 0.3672 mV (4 trials/sign/point) | `sim/comparator-decision/records/20261122-123627-a22c816.md` |
| `sf`/−40 °C | post-layout *(historical, pre-#503 √2× injection)* | 0.1013 | [0.0797, 0.1166] | 32 | not measurable (every pair degenerate — all-one-way) | `sim/comparator-decision/records/20261122-123629-a22c816.md` |
| `sf`/125 °C | post-layout *(historical, pre-#503 √2× injection)* | 0.1852 | [0.1376, 0.2219] | 32 | Historical zero-midpoint estimate 0.1244 mV (4 trials/sign/point) | `sim/comparator-decision/records/20261122-123630-a22c816.md` |
| `fs`/−40 °C | post-layout *(historical, pre-#503 √2× injection)* | 0.1119 | [0.0848, 0.1314] | 32 | Width unmeasurable with a free midpoint. Historical zero-midpoint estimate 0.5266 mV (4 trials/sign/point) | `sim/comparator-decision/records/20261122-123631-a22c816.md` |

At extracted `tt`/27 °C the archived positive counts at signed overdrives
−0.2129, −0.1065, +0.1065 and +0.2129 mV were 4, 10, 14 and 14 out of
16 trials each. Fitting the four binomials to Φ((V − midpoint)/σ) gives
a midpoint of −0.1172 mV and σ of 0.2311 mV. The approximate 95% interval
profiles the midpoint at each width and retains twice the log-likelihood
drop ≤3.841. Its lower end overlaps the upper end of the pick-off interval.
The archived pairwise estimate was 0.2496 mV. At extracted `fs`/−40 °C
the sole positive decision was 1/4 at the highest input (+0.1678 mV).
A step at that level with arbitrarily small width fits the signed counts.
They cannot establish a 4.7-fold disagreement with the pick-off statistic.

**Superseded `fs`/125 °C clocked estimate (provenance reissue `20261204-000510-ba5e207b`
of the December run `20261203-211953-f93187d`).** Both clocked statistics
used the 1.296623 V steering bias and an 18.9031 V/V through-origin gain.
The archive predates per-seed retry logging. Its injection calibration
averaged the adaptive solver points. With equal independent sources set
to `diff / √2` per side, the archived pair check reported 0.6588 mV
differential at the preamp input (0.6636 mV target) and 0.3947 mV at the
steering gates (0.3944 mV target). The pick-off was **0.1230 mV rms
differential** (central 90% bootstrap interval **[0.0983, 0.1427] mV**,
32 seeds), compared with 0.1951 mV in the earlier run. Its decision-transition cross-check
(statistic (b), 4 seeds/sign/point) gave a **historical zero-midpoint estimate of 0.0802 mV** from the single
non-degenerate `k = 0.75` pair (`+Vod 4/4`, `-Vod 1/4`, 0 unresolved; `k = 1.5`
was degenerate `4/4` vs `0/4`). At a free transition midpoint these counts do not identify a finite width.

On a uniform time grid the archived source amplitudes gave **0.6300 mV**
at the input and **0.3744 mV** at the gates, about 5% below the intended
differential targets. The current bench uses the mean steering bias and
a centered gain of 17.0582 V/V. Its clocked pick-off spread awaits a
new fleet run. [Append-only withdrawal](comparator-decision/records/20261204-073421-1cec3007.md) · [Calibration and common-mode diagnostics](../spec/decision-records/DR-013-noise-normalization-and-dr006-reconciliation.md#context).

**The cross-check remains coarse at 4 seeds/point, and the remaining nine
historical `noise-tran` records cannot be directly ratioed against the
superseded `fs`/125 °C figure.** At 4 seeds/sign/point a single decision flip
shifts the pair σ by tens of percent, so statistic (b) does not independently
corroborate statistic (a) post-layout. The other six extracted corners and
three schematic corners remain on historical pre-#503 records (injected at
$\sqrt{2}\times$ differential RMS; their records also
carry the retired "95% CI" label for the 50th/950th bootstrap order
statistics). Raising statistic (b) to corroborating sample size and re-running
the non-binding corners under schema 4 remain open work.

### Verdict — read this before citing the row

**Whole-comparator compliance with the 1.0 mV target remains open on the
available evidence.** The operator ruled Option B of DR-013 on 2026-12-25:
the target basis is re-opened and the stretch failure is carried.

1. DR-002 specifies ≤1.0 mV rms differential target and ≤0.6 mV stretch.
2. **AC preamp noise.** At extracted `fs`/125 °C, corrected balanced drive
   gives **0.6636 mV rms** over 1 kHz–1 GHz, the largest of the seven AC
   integrals. If the preamp contributed that RMS through the same decision
   aperture as the other sources, and the preamp were uncorrelated with their sum,
   the remaining budget would be `sqrt(1.0² − 0.6636²)` = **0.748 mV rms**.
   The AC bench does not measure the clocked preamp contribution.
   [AC record](comparator-decision/records/20261203-220120-c90b25da.md).
3. **Superseded clocked result at extracted `fs`/125 °C.** For the modeled preamp, steering
   pair and tail the archived gain and source calibration give a pick-off σ of **0.1230 mV rms** (32 seeds, central 90%
   bootstrap interval **[0.0983, 0.1427] mV**). The decision-transition
   counts at four trials per sign and level leave a free-midpoint width unmeasurable. The clocked
   bench sets its white preamp injection from the AC result, then weights it
   through the decision aperture. A quadrature sum of the AC integral and the
   pick-off estimate or its interval endpoint would count the preamp twice.
   [Clocked record correction](comparator-decision/records/20261204-073421-1cec3007.md).

   Option B requires decision-referred measurements or conservative bounds
   covering all seven graded corners for reset PMOS, regenerative PMOS and
   clock-shaper noise, and resistor thermal noise outside the two AC partitions. The extracted `CLKT` node couples unequally to `OUTN`
   and `OUTP`. The combined bound must use the same decision aperture and
   account for covariance. The separate decision-transition cross-check at
   `fs`/125 °C needs ≥64 independent trials per sign per informative overdrive
   and a reported uncertainty.
   [Verification follow-up #508](https://github.com/2AMLogic/sky130-comparator/issues/508).
4. **The stretch figure is breached at three of seven corners on the corrected
   balanced-drive AC basis** at nominal 1.8 V. The ±10% supply endpoints remain ungraded. The failures occur at the three 125 °C hot corners
   (`ff`/125 °C `0.600903 mV`, `sf`/125 °C `0.605758 mV`, `fs`/125 °C
   `0.663605 mV`), graded before rounding; `tt`/27 °C (`0.464047 mV`) and the
   three −40 °C corners clear. (Historical √2-scaled count was 4 of 7; unscaled
   archived `Vinp`-only logs give the same 3 of 7, with `ff`/125 °C at
   `0.600022 mV`.) Clocked whole-comparator stretch compliance remains open pending
   decision-referred bounds at all seven corners.

The SG13G2 sibling measured a 1.305 mV rms grid mean with regenerative-pair
and reset-device sources included. The front-end-only configuration in the same
campaign averaged 1.356 mV, already above its 1.0 mV target. The different process, source sets and decision
statistic preclude transferring either the total or the increment to SKY130.
[SG13G2 campaign and model limitations](https://github.com/2AMLogic/sg13g2-comparator/blob/720b33ac21e92a47d54be56d745de0281720c083/sim/klt-corner-verification/campaigns/20261009-issue81/noise_full.md)

---

## 3. Decision time vs. overdrive

- **Status**: RATIFIED by [DR-005](../spec/decision-records/DR-005-full-corner-campaign.md) (open since DR-002, anchored by DR-004).
- **Bounds**: target ≤ 1.5 ns at 50 mV overdrive, 1.8 V; stretch ≤ 0.8 ns at 50 mV.
- **Method.** For each overdrive, `run.py regen` times the first sample after
  evaluate starts at which the magnitude of the differential output exceeds
  half the supply (0.9 V). The decision is correct only if the sign of
  `V(outp) − V(outn)` at that crossing matches the sign of the applied input.
  An opposite-sign crossing is a wrong-polarity decision. If neither sign
  crosses within 40 ns, the result is a non-decision. Both bounds use +50 mV.

### All seven graded corners, both provenances

| Corner | Schematic @ 50 mV | Post-layout @ 50 mV | Ratio | Correct decisions out of 8 (schematic / previous extracted / current extracted) | Post-layout record |
|---|---|---|---|---|---|
| `tt`/27 °C | 0.4025 ns | 0.5825 ns | 1.447× | 8 / 6 / 8 | `sim/comparator-decision/records/20261122-123611-a22c816.md` |
| `ss`/−40 °C | 0.3575 ns | 0.5225 ns | 1.462× | 7 / 3 / 6 | `sim/comparator-decision/records/20261122-123612-a22c816.md` |
| `ff`/125 °C | 0.4975 ns | 0.6875 ns | 1.382× | 8 / 8 / 8 | `sim/comparator-decision/records/20261122-123614-a22c816.md` |
| `sf`/−40 °C | 0.3475 ns | 0.5125 ns | 1.475× | 8 / 5 / 8 | `sim/comparator-decision/records/20261122-123617-a22c816.md` |
| `sf`/125 °C | 0.4725 ns | 0.6625 ns | 1.402× | 8 / 7 / 8 | `sim/comparator-decision/records/20261122-123615-a22c816.md` |
| `fs`/−40 °C | 0.3725 ns | 0.5375 ns | 1.443× | 8 / 5 / 8 | `sim/comparator-decision/records/20261122-123616-a22c816.md` |
| `fs`/125 °C | 0.5375 ns | **0.7575 ns** | **1.409×** | 8 / 7 / 8 | `sim/comparator-decision/records/20261122-123613-a22c816.md` |

Schematic-level records, in the same corner order:
`sim/comparator-decision/records/20261121-033724-4d73da9.md`,
`sim/comparator-decision/records/20261121-033832-4d73da9.md`,
`sim/comparator-decision/records/20261121-033850-4d73da9.md`,
`sim/comparator-decision/records/20261121-033907-4d73da9.md`,
`sim/comparator-decision/records/20261121-033940-4d73da9.md`,
`sim/comparator-decision/records/20261121-033955-4d73da9.md`,
`sim/comparator-decision/records/20261121-034048-4d73da9.md`.

For the previous extracted counts, follow the two `Supersedes` links from
each current record to the corresponding 0.42 µm sweep. Only `ff`/125 °C
already had eight correct decisions. Six corners now resolve all eight.

At +50 mV, the schematic times reproduce the previous campaign at the
displayed precision. The extracted times rose at six corners, by 3.9 %
(`sf`/125 °C) to 15.8 % (`sf`/−40 °C), including 9.4 % at `tt`/27 °C.
At `fs`/125 °C the time fell from 0.7725 to 0.7575 ns. The range of
extracted-to-schematic timing ratios narrowed from 1.273–1.437× to
1.382–1.475×.

### Verdict and caveats

- **Target bound: met at all seven corners.** Worst case `fs`/125 °C,
  0.7575 ns against ≤ 1.5 ns — 1.98×.
- **Stretch bound.** All seven extracted sweeps meet 0.8 ns at +50 mV. The
  smallest margin is 0.0425 ns (1.06×) at `fs`/125 °C with the committed
  lumped-star supply model. A controlled extraction comparison would be needed
  to determine the direction of any delay change or to rank timing sensitivity
  against that of the other rows.
- **Low-overdrive polarity at `ss`/−40 °C.** The earlier polarity-aware
  extracted rerun recorded three correct decisions and five non-decisions
  (+0.5, +1, +2, +5 and +10 mV). The current sweep records six correct
  decisions and two wrong-polarity crossings, at +0.5 mV (3.2425 ns) and
  +1 mV (3.8425 ns). The current schematic sweep has one non-decision at
  +0.5 mV. At the graded +50 mV input the current extracted decision has
  the correct sign at 0.5225 ns.
  [Earlier polarity-aware rerun](comparator-decision/records/20261001-232341-e2b808c.md) ·
  [Current extracted sweep](comparator-decision/records/20261122-123612-a22c816.md)

---

## 4. Kickback

- **Status**: bound RATIFIED by [DR-002](../spec/decision-records/DR-002-target-spec-ratification.md) (as a bound the then-current design did **not** meet); design first measured compliant by [DR-004](../spec/decision-records/DR-004-comparator-preamp-supersession.md); PVT set completed by DR-005 and post-layout by the extracted-netlist campaign.
- **Bounds**: target ≤ 5 mV disturbance into a 1 kΩ source impedance at the input nodes on a single decision edge; stretch ≤ 2 mV.
- **Method**: `run.py kickback` — `VINP`/`VINN` biased at `VCM` through an explicit 1 kΩ series resistor each (`loaded`), held at DC at `VCM` ±25 mV (a fixed 50 mV differential input overdrive, no input transient); the clock makes the one reset→evaluate transition; peak absolute deviation from each node's own settled pre-edge value. A zero-impedance `ideal` control must collapse to (numerically) zero, or the measurement is not isolating a source-impedance-dependent effect at all.

### All seven graded corners, both provenances

| Corner | Schematic | Post-layout | Ratio | `ideal` control (PL) | Post-layout record |
|---|---|---|---|---|---|
| `tt`/27 °C | 1.8902 mV | 2.2931 mV | 1.213× | 0.0000 mV | `sim/comparator-decision/records/20261122-123556-a22c816.md` |
| `ss`/−40 °C | 1.8605 mV | 2.3602 mV | 1.269× | 0.0000 mV | `sim/comparator-decision/records/20261122-123602-a22c816.md` |
| `ff`/125 °C | 1.7677 mV | 1.9604 mV | 1.109× | 0.0000 mV | `sim/comparator-decision/records/20261122-123604-a22c816.md` |
| `sf`/−40 °C | 2.0208 mV | **2.7204 mV** | **1.346×** | 0.0000 mV | `sim/comparator-decision/records/20261122-123559-a22c816.md` |
| `sf`/125 °C | 1.7837 mV | 2.0079 mV | 1.126× | 0.0000 mV | `sim/comparator-decision/records/20261122-123600-a22c816.md` |
| `fs`/−40 °C | 1.8408 mV | 2.2898 mV | 1.244× | 0.0000 mV | `sim/comparator-decision/records/20261122-123601-a22c816.md` |
| `fs`/125 °C | 1.6091 mV | 1.6932 mV | 1.052× | 0.0000 mV | `sim/comparator-decision/records/20261122-123603-a22c816.md` |

Schematic-level records, in the same corner order:
`sim/comparator-decision/records/20261120-224448-059ee87.md`,
`sim/comparator-decision/records/20261121-034500-4d73da9.md`,
`sim/comparator-decision/records/20261121-033648-4d73da9.md`,
`sim/comparator-decision/records/20261121-034032-4d73da9.md`,
`sim/comparator-decision/records/20261121-034028-4d73da9.md`,
`sim/comparator-decision/records/20261121-034044-4d73da9.md`,
`sim/comparator-decision/records/20261121-034103-4d73da9.md`.

The schematic peaks reproduce the superseded figures at the displayed precision.
With the 0.35 µm resistor layout and re-qualified toolchain, the extracted
peaks fell 13–15 % across all seven corners. At `sf`/−40 °C the peak fell from
3.1989 to 2.7204 mV, and at `tt`/27 °C it fell from 2.6767 to 2.2931 mV.

### Verdict and caveats

- **Target bound: met at all seven corners.** Worst case `sf`/−40 °C,
  2.7204 mV against ≤ 5 mV — 1.84×. The row is **not** re-opened.
- **Stretch figure: breached at five of seven corners, down from six** — the
  re-measurement brought `ff`/125 °C under the 2 mV figure (1.9604 mV, 2 %
  clear), leaving `tt`/27 °C (2.2931), `ss`/−40 °C (2.3602), `sf`/−40 °C
  (2.7204, worst, 36 % over), `sf`/125 °C (2.0079, over by 0.4 %) and
  `fs`/−40 °C (2.2898) breached and `fs`/125 °C (1.6932) clearing as before.
  Recorded, not legislated away — the stretch figure is unchanged and is not a
  compliance requirement. On the schematic side the single stretch breach is
  unchanged: `sf`/−40 °C at 2.0208 mV, over by 1 %.
- **The post-layout penalty is not a corner-independent constant.** It ranges
  1.052×–1.346× and is systematically larger at the **cold** corners
  (`sf`/−40 °C 1.346×, `ss`/−40 °C 1.269×, `fs`/−40 °C 1.244×) than the hot
  ones (`ff`/125 °C 1.109×, `sf`/125 °C 1.126×, `fs`/125 °C 1.052×). Layout
  penalty and schematic worst case therefore **reinforce rather than cancel**.
  Scaling the `tt`/27 °C ratio onto `sf`/−40 °C would have predicted ≈ 2.44 mV
  against the 2.7204 mV measured (10 % low) — which is why this row needed
  measuring at every corner rather than extrapolating from one.
- Historical note, for anyone reading an older claim: this row measured
  144.60 mV at `tt`/27 °C on the DR-001 single-tail design
  (`sim/comparator-decision/records/20260916-060139-f1eb978.md`) and 85.71 mV
  after [DR-003](../spec/decision-records/DR-003-kickback-slew-limited-clock.md)'s
  soft-clock shaper
  (`sim/comparator-decision/records/20260921-185208-bb32850.md`). DR-004's
  topology change is what made the row compliant; those two figures
  characterize superseded designs and are context, not evidence for any row
  above.

---

## 5. Supply / power

- **Status**: **RATIFIED** — [DR-015](../spec/decision-records/DR-015-supply-power-at-100mhz.md) (2026-12-13, decided by the
  operator) replaced the row's DRAFT figures after measuring the design. The
  bounds describe what the DR-004 topology costs and guard against
  regressions; they are not a requirement the design was built to meet.
- **Bounds**: target ≤ 750 µW average (7.5 pJ per decision); stretch ≤ 500 µW
  average (5.0 pJ per decision).
- **Conditions, all part of the bound**: 100 MHz clock, 50 % evaluate duty,
  one decision per period; +10 mV differential input about a 0.9 V common
  mode, 10 fF on each output; 1.62 V to 1.98 V supply, over the seven graded
  PVT corners. Average over complete settled periods, as `run.py power`
  computes it.
- **Graded on the extracted netlist**; the schematic figure is reported
  beside it.
- **Superseded**: the DRAFT figures [DR-002](../spec/decision-records/DR-002-target-spec-ratification.md)
  left — ≤ 50 µW target, ≤ 20 µW stretch, at a clock rate left TBD — stand in
  that record and in DR-015's Context. The preamplifier's ~95 µW reset
  current alone exceeds them.
- **The supply-flavor half is settled**: sky130 ships no complementary 3.3 V
  enhancement device pair, so the 1.8 V core flavor is the only
  complementary-CMOS option at this node. That half of the row is not in
  question.

### Grading against DR-015 (issue #568)

Sixteen records from one batch job (`sim/comparator-decision/power-batch.sh`)
at repository commit `df5881aa`, on ngspice 47 and sky130A `f6eeac7dad08`:
the seven graded corners at 1.98 V on both netlists, then the extracted
netlist at `tt`/27 °C at 1.8 V and 1.62 V. Every point runs at DR-015's
conditions (10 ns period, 50 % evaluate duty, +10 mV about the nominal
VCM = 0.9 V, 10 fF per output; first 3 of 8 periods excluded) and passes the
sum and 1 % convergence self-checks. Energy per decision is the mean energy
per retained period; one decision is made per period.

| Corner | Extracted E/decision (pJ) | Extracted P_avg (µW) | Schematic E/decision (pJ) | Schematic P_avg (µW) | Extracted / schematic | Extracted record | Schematic record |
|---|---|---|---|---|---|---|---|---|
| `tt`/27 °C | 4.1419 | 414.19 | 5.5066 | 550.66 | 0.752 | `sim/comparator-decision/records/20261214-071745-df5881a.md` | `sim/comparator-decision/records/20261214-071812-df5881a.md` |
| `ss`/−40 °C | **4.6332** | **463.32** | **6.7164** | **671.64** | **0.690** | `sim/comparator-decision/records/20261214-071749-df5881a.md` | `sim/comparator-decision/records/20261214-071815-df5881a.md` |
| `ff`/125 °C | 3.7284 | 372.84 | 4.6284 | 462.84 | 0.805 | `sim/comparator-decision/records/20261214-071753-df5881a.md` | `sim/comparator-decision/records/20261214-071819-df5881a.md` |
| `sf`/−40 °C | 4.0046 | 400.46 | 5.1209 | 512.09 | 0.782 | `sim/comparator-decision/records/20261214-071757-df5881a.md` | `sim/comparator-decision/records/20261214-071822-df5881a.md` |
| `sf`/125 °C | 3.8805 | 388.05 | 4.8723 | 487.23 | 0.796 | `sim/comparator-decision/records/20261214-071801-df5881a.md` | `sim/comparator-decision/records/20261214-071826-df5881a.md` |
| `fs`/−40 °C | 4.522 | 452.20 | 6.5179 | 651.79 | 0.694 | `sim/comparator-decision/records/20261214-071804-df5881a.md` | `sim/comparator-decision/records/20261214-071829-df5881a.md` |
| `fs`/125 °C | 3.9628 | 396.28 | 5.1113 | 511.13 | 0.775 | `sim/comparator-decision/records/20261214-071808-df5881a.md` | `sim/comparator-decision/records/20261214-071833-df5881a.md` |

Supply range, extracted netlist at `tt`/27 °C. Power rises with supply, so
the 1.98 V points above bound the range.

| Supply | E/decision (pJ) | reset (pJ) | evaluate (pJ) | P_avg (µW) | Record |
|---|---|---|---|---|---|
| 1.62 V | 2.0492 | 0.68751 | 1.3617 | 204.92 | `sim/comparator-decision/records/20261214-071840-df5881a.md` |
| 1.8 V | 2.9712 | 0.9009 | 2.0703 | 297.12 | `sim/comparator-decision/records/20261214-071836-df5881a.md` |
| 1.98 V | 4.1419 | 1.1508 | 2.9911 | 414.19 | `sim/comparator-decision/records/20261214-071745-df5881a.md` |

Reading, against the two DR-015 figures:

- **Target (≤ 750 µW): met** on both netlists at every graded corner, at
  1.98 V where power peaks. Worst case `ss`/−40 °C: 463.32 µW extracted
  (1.62× margin) and 671.64 µW schematic (1.12×).
- **Stretch (≤ 500 µW): met on the extracted netlist only.** All seven
  extracted corners clear it (worst 463.32 µW, 1.08×). The schematic
  netlist breaches it at five of seven, by up to 34 % (`ss`/−40 °C
  671.64 µW); only `ff`/125 °C (462.84 µW) and `sf`/125 °C (487.23 µW)
  clear it.
- **The gap between the netlists is modelled wire resistance.** `klt
  extract` lumps each net's series resistance per device terminal, and that
  resistance limits the latch current, mostly on signal nets. DR-015's
  sensitivity runs show it: with all interconnect series resistance removed
  the extracted worst case rises from 463 to 663 µW, within 2 % of the
  schematic 672 µW, while removing the supply nets' resistance alone moves
  it only to 473 µW. The extracted figure is therefore only as good as that
  model. No distributed-resistance extraction has been run; if one is run
  and the extracted power rises, this row is graded again
  ([DR-015](../spec/decision-records/DR-015-supply-power-at-100mhz.md) Consequences).
- **The T1 item-5 envelope measures the same thing.** One `klt sim` batch job
  over the same seven extracted corners, `sim/comparator-decision/klt-t1/report-power.json`,
  grades a single average-delivered-power card against the 750 µW target:
  worst case 463.35 µW at `ss`/−40 °C, and every corner within 0.05 % of the
  records above (`sim/comparator-decision/klt-t1/README.md`).
- **Outside the bound.** The latch keeps drawing current for as long as the
  clock is high, so a higher evaluate duty raises power: at 70 % the
  schematic worst corner reaches 914 µW, above the target (DR-015
  Sensitivity). Another clock rate, duty or load needs its own measurement.

### What else has been measured

| Quantity | Condition | Figure | Source |
|---|---|---|---|
| Static (reset-phase) supply current | `tt`/27 °C, `ss`/−40 °C, `ff`/125 °C | ~51–55 µA | `spec/dr-004-support/evaluate_idd_probe.spice` (DR-004 §Consequences) |
| Evaluate-phase supply current | same three corners | ~344–564 µA | `spec/dr-004-support/evaluate_idd_probe.spice` (DR-004 §Consequences) |
| Implied static power at 1.8 V | — | **~95 µW** | derived from the row above |
| Worst \|I(VDD)\| over the reset settle window, **schematic** | 5-corner reset set | 4.228e−05 … 6.756e−05 A | `sim/comparator-decision/records/20261121-033635-4d73da9.md` |
| Worst \|I(VDD)\| over the reset settle window, **post-layout** | same 5-corner set | 4.941e−05 … 6.728e−05 A | `sim/comparator-decision/records/20261122-123558-a22c816.md` |

The two `reset` records are the only committed evidence records that carry a
supply-current column at all, and they carry it as criterion (4) of a
**pass/fail reset-integrity screen**, not as a power measurement: what that criterion rests on is the separation between the
as-drawn figure and the GND-tied positive control (8.376e−04 … 1.056e−03 A
schematic, 6.292e−04 … 7.698e−04 A post-layout — corner by corner, 12–24×
the as-drawn figure schematically and 9–16× post-layout), not the absolute
level. The schematic→post-layout comparison on the as-drawn column is
therefore reported here as an overlap of ranges, not a ratio: the layout
does not move it materially, and the re-qualification reproduced the
schematic column exactly.

### Energy split at 1.8 V, schematic (issue #134)

The first average-power campaign: `run.py power` on the verified `repo-script`
batch route (`sim` image, ngspice 47, sky130A `f6eeac7dad08`), one record
per point at repository commit `353e129`, at DR-015's clock, duty, input and
load. The common mode is held at the nominal VCM = 0.9 V (it is not tracked
to VDD/2 at the supply endpoints, so the 1.62 V point ran at 55.6 % and the
1.98 V point at 45.5 % of supply). All nine points pass the sum (reset +
evaluate = full period) and 1 % convergence self-checks. The preamp tail
gate is tied to VDD, so the preamp continues to draw bias current during
reset and evaluate.
[Preamp tail connection](comparator-decision/testbench/comparator_core.spice)

| Corner | Temp | Supply | E/period (pJ) | reset (pJ) | evaluate (pJ) | P_avg @ 10 ns (µW) | Convergence | Record |
|---|---|---|---|---|---|---|---|---|
| tt | 27 °C | 1.8 V | 3.7727 | 0.89111 | 2.8816 | 377.27 | 1.13e-05 | `sim/comparator-decision/records/20261124-014428-353e129.md` |
| ss | -40 °C | 1.8 V | 4.4926 | 0.88679 | 3.6059 | 449.26 | 7.99e-06 | `sim/comparator-decision/records/20261124-014445-353e129.md` |
| ff | 125 °C | 1.8 V | 3.263 | 0.88776 | 2.3752 | 326.3 | 1.78e-05 | `sim/comparator-decision/records/20261124-014507-353e129.md` |
| sf | -40 °C | 1.8 V | 3.3212 | 0.95557 | 2.3657 | 332.12 | 9.56e-06 | `sim/comparator-decision/records/20261124-014524-353e129.md` |
| sf | 125 °C | 1.8 V | 3.4619 | 0.8872 | 2.5747 | 346.19 | 1.33e-05 | `sim/comparator-decision/records/20261124-014540-353e129.md` |
| fs | -40 °C | 1.8 V | 4.3202 | 0.87473 | 3.4454 | 432.02 | 1.05e-05 | `sim/comparator-decision/records/20261124-014559-353e129.md` |
| fs | 125 °C | 1.8 V | 3.6186 | 0.81995 | 2.7986 | 361.86 | 1.41e-05 | `sim/comparator-decision/records/20261124-014619-353e129.md` |
| tt | 27 °C | 1.62 V | 2.4767 | 0.67201 | 1.8047 | 247.67 | 1.09e-05 | `sim/comparator-decision/records/20261124-014632-353e129.md` |
| tt | 27 °C | 1.98 V | 5.5066 | 1.1529 | 4.3536 | 550.66 | 1.12e-05 | `sim/comparator-decision/records/20261124-014653-353e129.md` |

Reading:

- Against DR-015, the seven 1.8 V points and the 1.62 V point clear both
  figures; the schematic 1.98 V point clears the target only.
- Energy per decision spans 3.263–4.493 pJ across the seven graded PVT
  points at 1.8 V (highest `ss`/−40 °C 4.493 pJ; lowest `ff`/125 °C
  3.263 pJ).
- Supply endpoints at `tt`/27 °C: 2.477 pJ at 1.62 V and 5.507 pJ at 1.98 V
  (3.773 pJ at 1.8 V), i.e. energy rises at roughly the fourth power of
  supply over this ±10 % range (fitted exponent ≈ 3.98: 1.62→1.80 V gives
  3.99, 1.80→1.98 V gives 3.97), steeper than the square law of a
  dynamic-only CV²f expectation — a square law would under-predict the
  1.98 V point by about 17 %. The DR-004 preamplifier's static term also
  scales with supply.
- The reset/evaluate split is ≈ 24 % / 76 % at `tt`/27 °C, 1.8 V. The reset
  share includes clock-edge and node-recharge charge, so it is not directly
  comparable with the ~95 µW static (DC) figure above.

### Verdict

- **The row is ratified and the design meets its target at every graded
  corner on both netlists**: worst case 463.32 µW extracted and 671.64 µW
  schematic (`ss`/−40 °C, 1.98 V) against ≤ 750 µW, at 100 MHz, 50 %
  evaluate duty, +10 mV and 10 fF per output.
- **The stretch holds on the extracted netlist only** (463.32 µW against
  ≤ 500 µW). The schematic netlist breaches it at five of seven corners.
  The extracted figure is lower because the modelled wire resistance limits
  the latch current; if a distributed-resistance extraction raises it, the
  row is graded again.
- T1 item 5 grades the row from a `klt sim` envelope that agrees with these
  records to within 0.05 % at every corner.
- The bound is stated at one clock rate, duty and load. Another duty moves
  power by more than the target margin (70 % duty: 914 µW schematic), and
  average power at another clock rate is unmeasured.

---

## Prior art — sky130-sar-adc (same-PDK context, not ported)

These are schematic measurements of the SAR-ADC’s embedded comparator. They
give historical context for rows 1–3. The SAR-ADC records identify sky130A at
open_pdks `c6d73a35f524070e85faff4a6a9eef49553ebc2b` and ngspice-46.
The record IDs below refer to the [SAR-ADC measurement archive at
`9e7c5177`](https://github.com/2AMLogic/sky130-sar-adc/tree/9e7c51774cd36c855c99d3c70c8ea084b29c91b1/sim/comparator-decision/records).

- **Random offset.** At `tt_mm`/27 °C and 1.8 V, the original fixed-time
  pick-off gave a mean of **35.24 mV** and σ of **97.08 mV** over 16 draws
  at the first-pass `W = 4 µm` input-pair sizing (`20260821-071918-433a294`).
  Its gain fit of 4.2083 V/V covered 1–10 mV, yet the largest draw
  extrapolated to about 225 mV. The mean was only 1.45 standard errors from
  zero (35.2441 ± 24.2706 mV). On the amended circuit, the fixed-time
  pick-off gave **σ = 3.2121 mV** over 24 draws (`20260906-082728-7724af3`).
  Per-draw decision-boundary bisection gave **σ = 4.3274 mV** over just three
  draws (`20261003-051649-e123d0e`), with a reported standard error of about
  **2.16 mV** (50%).
- **Systematic offset.** With mismatch disabled, the schematic bisection used
  a 20 ns evaluation window at 1.8 V (`20261002-203719-c898d06`). At
  `tt`/27 °C the last negative decision was at −0.054932 mV and the first
  positive one at zero. The bracket gives **−0.0275 ± 0.0275 mV**. At
  `ss`/−40 °C the zero-input probe did not decide. The negative edge lies between
  −0.054932 mV and zero, and the positive edge between zero and +0.054932 mV.
  Their midpoint gives a systematic offset of **0 ± 0.0275 mV**. Both offset
  intervals include zero, so the systematic offset is unresolved at both
  corners. [SAR-ADC DR-020](https://github.com/2AMLogic/sky130-sar-adc/blob/9e7c51774cd36c855c99d3c70c8ea084b29c91b1/spec/decision-records/DR-020-comparator-offset-and-dead-band-spec-rows.md)
- **Input-referred noise.** At `tt`/27 °C and 1.8 V, the original circuit’s
  estimated differential noise was **0.7064 mV rms** (`20260821-072003-433a294`).
  After DR-004 Amendment A replaced the 9-device circuit, the estimate was
  **0.6808 mV rms** (`20260906-064530-eedd532`). The amended AC model
  integrates the input-referred noise over 1 kHz–1 GHz during the integration
  phase and omits the cross-coupled latch pairs. The published figures use
  the historical √2 scaling. As in §2, the amended deck already measures
  differential output noise with VINP driven and VINN at AC ground.
  [Archived SAR-ADC AC deck](https://github.com/2AMLogic/sky130-sar-adc/blob/9e7c51774cd36c855c99d3c70c8ea084b29c91b1/sim/comparator-decision/netlist-snapshots/20260906-064530-eedd532.spice)
- **Decision time.** At `tt`/27 °C and 1.80 V, the original sweep
  (`20260821-065653-433a294`) measured **0.5325–1.3975 ns** from +50 to
  +0.5 mV. Its superseding nominal sweep on the amended 11-device circuit
  (`20260906-075157-7724af3`) measured **1.1125 ns at +50 mV** and
  **2.3575 ns at +0.5 mV** (1.69× the original +0.5 mV delay).
  A separate amended sweep (`20260906-074451-7724af3`) sampled nine
  one-at-a-time PVT points, with overdrives up to +10 mV. Its **4.3575 ns**
  maximum occurred at `tt`/27 °C, 1.62 V and +0.5 mV.

---

## Coverage — what is and is not measured post-layout

| Sub-command | Row(s) it feeds | Post-layout corner coverage | Gap |
|---|---|---|---|
| `kickback` | 4 | **7 of 7** graded corners | none |
| `regen` | 3 | **7 of 7** graded corners | none |
| `noise` (AC) | 2 | **7 of 7** graded corners | standalone schematic AC record at `tt`/27 °C only. The KLT report supplies measurements for all seven schematic comparisons in §2 |
| `offset` | 1 | **5 of 5** `_mm` corners (all at 27 °C; the four non-`tt_mm` ones by [#80](https://github.com/2AMLogic/sky130-comparator/issues/80)) | none at N=16; N=200 post-layout at `tt_mm` and `ff_mm` only (#412; both also through the pick-off runner, #154), and at N=16 the 2.3 % post-layout corner spread is unresolved inside an 18.3 % relative SE. The gain calibration is one-sided, with ideal-device points at 0…+10 mV only, so using G_0 for negative draws assumes a representative gain (row 1, "Which gain refers the spread to the input") |
| `offset-bisect` | 1 (systematic term) | 2 corners (`tt`/27 °C, `ss`/−40 °C), both provenances — proposed DR-007 companion row | not a PVT sweep; the other five graded corners carry no decision-referred offset |
| `noise-tran` | 2 | 0 of 7 with a current clocked estimate | All three schematic records use historical injection. A layout ratio needs matching schematic and extracted calibrations. The superseded fs/125 °C cross-check had four trials per sign per point. |
| `reset` | 5 (current column) | **5 of 5** of its own corner set | none |
| `power` | 5 | **7 of 7** graded corners at 1.98 V, both provenances; extracted `tt`/27 °C also at 1.8 V and 1.62 V | the other six corners are unmeasured post-layout at 1.8 V and 1.62 V; the supply range is graded at its top, where power peaks |

Two coverage facts that apply to every row above:

- **The supply nets have not been re-extracted with `klt extract
  --distributed-rc`.** The single lumped star R on `GND`/`VDD` is 48.7 % of the
  block's total series R. That describes the extracted model; it does not
  establish the size or sign of the supply contribution to any post-layout
  figure here. Treat the lumped-star model as a limitation; an upper-bound
  claim would need a controlled comparison or a justified bound per observable.
- **Superseded post-layout sets.** Two superseded generations of extracted
  records remain in the archive. The timing comparison in §3 cites the older
  layout for context. The current grades use the re-qualified records. The first (`20260925-065137-87f0013` …
  `20260925-072817-2e2ef84`) was extracted on an **off-pin** klt/klayout build
  whose per-net series resistances differ from the pinned build's by up to
  2.30×. The second (the set this report cited before the 2026-11-23 rebuild —
  `20260925-085247-4694692` through `20261002-004906-e2b808c`) was measured on
  the **0.42 µm** resistor layout at the retired `c6d73a35` PDK pin under
  ngspice-46. Each superseding record names its predecessor in `Supersedes`,
  and [`check-requalify-plan.py`](comparator-decision/check-requalify-plan.py)
  now gates that every plan entry's chain ends at a `f6eeac7` terminal.

## Open items this report carries

These are stated so a reader does not mistake an aggregated report for a closed
one:

- **Offset after re-qualification.** Schematic σ rose 27.8–31.3 % across
  five corners at N=16. At N=200 it rose 6.1 % at `tt_mm` and 6.4 % at
  `ss_mm`. The PDK and ngspice changed together, leaving the cause unresolved.
  The schematic sample estimates clear both figures. At N=200 the extracted
  95 % upper limits clear the stretch at `tt_mm` and `ff_mm`. The pick-off
  runner's N=200 records clear it on their through-zero gains (7.3031 mV at
  `tt_mm`, 7.3251 mV at `ff_mm`) and reach 8.0897 and 8.1201 mV on a
  free-intercept gain, so at both corners the stretch clearance depends on
  the calibration. The other three corners remain unresolved (§1).
- **Row 2’s clocked cross-check.** The historical low-count decision data
  leave substantial uncertainty at extracted `tt`/27 °C and cannot identify
  a free-midpoint width at either `fs` corner. The larger extracted
  `fs`/125 °C decision campaign is tracked in [#511](https://github.com/2AMLogic/sky130-comparator/issues/511).
- **Row 2's clocked layout comparison.** Matching reconciled runs on both DUTs
  at the same PVT are still needed to isolate the layout contribution.
- **The ≤ 0.6 mV stretch figure on row 2** stays breached at three of seven
  corners on the balanced-drive AC basis (the three 125 °C hot corners; down
  from the historical four of seven; proposed DR-013). Clocked decision-noise stretch compliance remains open.
- **Row 2’s omitted device noise and historical clocked records.**
  `noise-tran` omits reset PMOS, regenerative PMOS and clock-shaper noise, and
  the nine non-`fs`/125 °C `noise-tran` records remain on historical pre-#503
  ($\sqrt{2}\times$ over-injected) amplitudes.
- [#66](https://github.com/2AMLogic/sky130-comparator/issues/66) — the
  post-layout systematic term (0.6515–0.6622 mV by fixed-time pick-off across
  the `_mm` set) and the mismatch-disabled extracted decision boundaries
  (−0.0391 mV at `tt`/27 °C and +1.9141 mV at `ss`/−40 °C) and the sub-2 mV decision-polarity asymmetry (now
  concentrated in `ss`/−40 °C's two WRONG-POLARITY points, row 3). Affects
  rows 1, 2 and 3 as a caveat; touches no bound, all of which are stated at
  50 mV overdrive or on σ alone.
- **Row 5's stretch rests on the extracted netlist.** The schematic netlist
  breaches ≤ 500 µW at five of seven corners, and the extracted figure is
  lower only because of the modelled wire resistance (§5, DR-015
  Sensitivity). No distributed-resistance extraction has been run; if one
  raises the extracted power, the row is graded again (DR-015 Consequences).
- **Row 1's post-layout sample size at three corners.** `ss_mm`, `sf_mm` and
  `fs_mm` have N=16 only, whose ≈ 18.3 % relative SE on a stdev is eight times
  the 2.3 % spread the five corners actually show. `tt_mm` and `ff_mm` have
  N=200 (#412) and have it on the pick-off fit as well (#154). The pick-off
  runner's N=200 at the other three corners awaits an operator ruling.
- **Row 1's stretch disposition awaits ratification**
  ([DR-014](../spec/decision-records/DR-014-zero-overdrive-offset-gain.md),
  **proposed**). Under the 0 → +1 mV secant convention all five extracted corners exceed
  8 mV on the sample estimate and the N=16 interval straddles it. At N=200,
  `tt_mm` and `ff_mm` clear 8 mV on the near-zero secant (§1). What would
  move it: N=200 at the other three corners, a measured sampling-rule
  sensitivity for G_0, and one −1 mV calibration deck per corner to measure
  the opposite secant. `offset.py` still reports the zero-intercept gain
  ([#515](https://github.com/2AMLogic/sky130-comparator/issues/515)).
  The matched N=16 schematic comparison is in §1. The N=200 schematic
  recalculation and adoption of the comparison are tracked in
  [#516](https://github.com/2AMLogic/sky130-comparator/issues/516).
- `klt extract --distributed-rc` on the supply nets, for every row's
  post-layout figure.

## What T1 item 8 `met` establishes — and what it does not

A `"kind": "generic"` evidence envelope's `status: "pass"` is a **claimant
assertion**, not a tool verdict. Nothing in `klt` reads this document. A `met`
item 8 therefore asserts exactly two things:

1. **Aggregation** — one artifact exists that covers all five target-spec rows
   with the evidence record behind each figure named.
2. **Currency** — the envelope verifies the bytes of this report and all
   indexed local artifacts. The SAR-ADC comparison cites an external commit.
   Its source records are outside the local hash inventory.

The `met` grade establishes evidence coverage and freshness. DR-006 Amendment 1
re-closed row 2 on the modeled fixed-time pick-off at extracted `fs`/125 °C.
Its source set omits regenerative and reset PMOS noise. The AC stretch
breaches remain recorded. Row 5's stretch holds only on the extracted
netlist, and that figure rests on the lumped wire-resistance model.
[Manifest guide](../manifests/README.md)

## Freshness enforcement

T1 item 8's manifest entry is **command-backed**, not file-backed:

```json
"8": { "command": ["python3", "scripts/characterization-envelope.py"] }
```

`klt signoff` runs that script and grades item 8 against *that run's own*
stdout. The script
([`scripts/characterization-envelope.py`](../scripts/characterization-envelope.py)):

1. re-hashes this report and every artifact listed in the
   [Evidence index](#evidence-index) below,
2. compares each against the hash pinned in
   [`sim/characterization-envelope.json`](characterization-envelope.json),
3. checks that the pinned set and the indexed set agree, and that every
   `sim/comparator-decision/records/*.md` path mentioned anywhere in this report
   *and* every artifact cited from a table row inside the numbered measurement
   sections (§1–§5, i.e. any non-record artifact too, such as
   `spec/dr-004-support/evaluate_idd_probe.spice` in §5) appears in the index, and
4. emits the generic envelope with `status: "pass"` only when all of that holds,
   and `status: "fail"` otherwise.

The drift signal is carried by the envelope's **`status` field**, not by the
exit code: `klt signoff` parses a command-backed entry's stdout *before* it
inspects `exit_status`, so a guard that exited nonzero while still printing
`status: "pass"` would grade `met` anyway. Editing this report without running
`python3 scripts/characterization-envelope.py --update` makes item 8 grade
`unmet`/`check_failed`.

This is the reason the entry is command-backed rather than file-backed: `klt`
0.6.0 listed no input-artifact field for the `generic` kind, so a generic
citation always reports `input_verified: null` and its freshness cannot be
anchored by the grader itself (filed upstream as
[2AMLogic/klayout-tools#2403](https://github.com/2AMLogic/klayout-tools/issues/2403)).
Running the hash comparison live, in-repo, closes that gap here without pinning a
`content_hash` the grader would never re-hash.

### Regenerating

```sh
python3 scripts/characterization-envelope.py --update    # re-pin after editing this report
python3 scripts/characterization-envelope.py             # emit the envelope (what klt runs)
python3 scripts/characterization-envelope.py --selftest  # hermetic negative controls
```

Then regenerate the committed signoff record per
[`manifests/README.md`](../manifests/README.md) → "Regenerating the evidence
record".

## Evidence index

Every artifact cited from a table row inside the numbered measurement sections
(§1–§5) below, plus every `sim/comparator-decision/records/*.md` evidence
record this report mentions anywhere else (prose included). The script above
pins each one by SHA-256; adding such a citation without adding it here (or
vice versa) is a `status: "fail"`. Citations in the provenance table at the
top of this report, or in prose outside those sections, are process/tooling
mentions and are not covered by this check.

| Artifact | Row(s) | What it carries |
|---|---|---|
| `sim/comparator-decision/records/20261121-073855-4d73da9.md` | 1 | `offset` N=16 `tt_mm`/27 °C, schematic (re-qualified: σ 1.7857 → 2.3027 mV) |
| `sim/comparator-decision/records/20261121-074337-4d73da9.md` | 1 | `offset` N=16 `ss_mm`/27 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-074654-4d73da9.md` | 1 | `offset` N=16 `ff_mm`/27 °C, schematic (re-qualified; the lowest schematic corner) |
| `sim/comparator-decision/records/20261121-075012-4d73da9.md` | 1 | `offset` N=16 `sf_mm`/27 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-075327-4d73da9.md` | 1 | `offset` N=16 `fs_mm`/27 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-082755-4d73da9.md` | 1 | `offset` N=200 `tt_mm`/27 °C, schematic (re-qualified; now agrees with N=16 to 0.7 %) |
| `sim/comparator-decision/records/20261121-085613-4d73da9.md` | 1 | `offset` N=200 `ss_mm`/27 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261122-123618-a22c816.md` | 1 | `offset` N=16 `tt_mm`/27 °C, post-layout — corrected reissue (0.35 µm, `f6eeac7`) |
| `sim/comparator-decision/records/20261122-123619-a22c816.md` | 1 | `offset` N=16 **`ss_mm`/27 °C, post-layout** — corrected reissue |
| `sim/comparator-decision/records/20261122-123620-a22c816.md` | 1 | `offset` N=16 **`ff_mm`/27 °C, post-layout** — corrected reissue; largest recorded zero-intercept sample estimate (7.5607 mV 3σ) and largest observed extracted/schematic σ ratio (1.232×) |
| `sim/comparator-decision/records/20261122-123621-a22c816.md` | 1 | `offset` N=16 **`sf_mm`/27 °C, post-layout** — corrected reissue |
| `sim/comparator-decision/records/20261122-123622-a22c816.md` | 1 | `offset` N=16 **`fs_mm`/27 °C, post-layout** — corrected reissue; carries the largest systematic term (0.6622 mV) |
| `sim/comparator-decision/klt-t1/yield/report-extracted-tt_mm.json` | 1 | `klt yield` over the N=200 post-layout offset campaign at `tt_mm`/27 °C |
| `sim/comparator-decision/klt-t1/yield/report-extracted-ff_mm-calibrated.json` | 1 | `klt yield` over the N=200 post-layout offset campaign at `ff_mm`/27 °C, referred to the input with the `ff` slope |
| `sim/comparator-decision/records/20261214-072500-ea548ea3.md` | 1 | N=200 post-layout offset at `ff_mm`/27 °C, both controls, `ff` calibration and χ² confidence limits |
| `sim/comparator-decision/records/20261214-061708-d59849e7.md` | 1 | N=200 post-layout offset at `tt_mm`/27 °C, both controls, calibration and χ² confidence limits |
| `sim/comparator-decision/records/20261221-151613-2559549.md` | 1 | Original `offset` N=200 `tt_mm`/27 °C post-layout record (#154), superseded by the statistical clarification below |
| `sim/comparator-decision/records/20261222-082236-c0e772d3.md` | 1 | Reissued N=200 `tt_mm`/27 °C post-layout record — through-zero gain, Wald interval on σ, same-seed negative control, production-yield inference withdrawn |
| `sim/comparator-decision/records/20261222-100752-bdaf73c.md` | 1 | Original `offset` N=200 `ff_mm`/27 °C post-layout record (#154), superseded by the statistical clarification below |
| `sim/comparator-decision/records/20261222-101211-4004b412.md` | 1 | Reissued N=200 `ff_mm`/27 °C post-layout record — through-zero gain, Wald interval on σ, same-seed negative control, production-yield inference withdrawn |
| `sim/comparator-decision/records/20261002-000502-e2b808c.md` | 1 | Superseded `offset-bisect` at schematic `tt`/27 °C, midpoint −0.0391 mV |
| `sim/comparator-decision/records/20261121-080004-4d73da9.md` | 1 | `offset-bisect` `tt`/27 °C, schematic — decision flip +0.0391 mV (the DR-007 / #66 counterfactual) |
| `sim/comparator-decision/records/20261121-080454-4d73da9.md` | 1 | `offset-bisect` `ss`/−40 °C, schematic — no single flip; non-decision band [−0.8203, +0.8203] mV |
| `sim/comparator-decision/records/20261122-123623-a22c816.md` | 1 | `offset-bisect` `tt`/27 °C, post-layout — decision flip −0.0391 mV |
| `sim/comparator-decision/records/20261122-123624-a22c816.md` | 1 | `offset-bisect` `ss`/−40 °C, post-layout — decision flip +1.9141 mV, the largest systematic term this report carries |
| `sim/comparator-decision/klt-t1/report-noise.json` | 2 | Seven schematic AC measurements with balanced drive |
| `sim/comparator-decision/records/20261203-220113-c90b25da.md` | 2 | `noise` AC `tt`/27 °C, schematic — provenance-only reissue of balanced-drive replay (#503; 0.4034 mV rms, drops √2 double-count) |
| `sim/comparator-decision/records/20261203-220114-c90b25da.md` | 2 | `noise` AC `tt`/27 °C, post-layout — provenance-only reissue of balanced-drive replay (#503; 0.4640 mV rms, clears 0.6 mV stretch) |
| `sim/comparator-decision/records/20261203-220115-c90b25da.md` | 2 | `noise` AC `ss`/−40 °C, post-layout — provenance-only reissue of balanced-drive replay (#503; 0.3831 mV rms) |
| `sim/comparator-decision/records/20261203-220116-c90b25da.md` | 2 | `noise` AC `ff`/125 °C, post-layout — provenance-only reissue of balanced-drive replay (#503; 0.6009 mV rms, breaches 0.6 mV stretch) |
| `sim/comparator-decision/records/20261203-220118-c90b25da.md` | 2 | `noise` AC `sf`/−40 °C, post-layout — provenance-only reissue of balanced-drive replay (#503; 0.3454 mV rms) |
| `sim/comparator-decision/records/20261203-220117-c90b25da.md` | 2 | `noise` AC `sf`/125 °C, post-layout — provenance-only reissue of balanced-drive replay (#503; 0.6058 mV rms, breaches 0.6 mV stretch) |
| `sim/comparator-decision/records/20261203-220119-c90b25da.md` | 2 | `noise` AC `fs`/−40 °C, post-layout — provenance-only reissue of balanced-drive replay (#503; 0.3844 mV rms) |
| `sim/comparator-decision/records/20261203-220120-c90b25da.md` | 2 | `noise` AC `fs`/125 °C, post-layout — provenance-only reissue of balanced-drive replay (#503; 0.6636 mV rms, binding corner, 1.51× under target) |
| `sim/comparator-decision/records/20261121-091933-4d73da9.md` | 2 | `noise-tran` `tt`/27 °C, schematic *(historical, pre-#503 √2× injection; central 90 % bootstrap interval)* |
| `sim/comparator-decision/records/20261121-094511-4d73da9.md` | 2 | `noise-tran` `ss`/−40 °C, schematic *(historical, pre-#503 √2× injection; central 90 % bootstrap interval)* |
| `sim/comparator-decision/records/20261121-100659-4d73da9.md` | 2 | `noise-tran` `ff`/125 °C, schematic *(historical, pre-#503 √2× injection; central 90 % bootstrap interval)* |
| `sim/comparator-decision/records/20261122-123625-a22c816.md` | 2 | `noise-tran` `tt`/27 °C, post-layout *(historical, pre-#503 √2× injection; 64 pick-offs, 16 trials/sign/point)* |
| `sim/comparator-decision/records/20261204-000510-ba5e207b.md` | 2 | `noise-tran` **`fs`/125 °C, post-layout** — superseded adaptive-grid calibration (#503; 0.1230 mV, central 90 % interval [0.0983, 0.1427] mV; DR-006 / proposed DR-013 closure case) |
| `sim/comparator-decision/records/20261204-073421-1cec3007.md` | 2 | Calibration correction for the archived extracted `fs`/125 °C draws. Withdraws their bound comparison and records the unidentifiable decision width. |
| `sim/comparator-decision/records/20261122-123626-a22c816.md` | 2 | `noise-tran` `ss`/−40 °C, post-layout *(historical, pre-#503 √2× injection; N=32/4)* |
| `sim/comparator-decision/records/20261122-123627-a22c816.md` | 2 | `noise-tran` `ff`/125 °C, post-layout *(historical, pre-#503 √2× injection; N=32/4)* |
| `sim/comparator-decision/records/20261122-123629-a22c816.md` | 2 | `noise-tran` `sf`/−40 °C, post-layout *(historical, pre-#503 √2× injection; N=32/4)* |
| `sim/comparator-decision/records/20261122-123630-a22c816.md` | 2 | `noise-tran` `sf`/125 °C, post-layout *(historical, pre-#503 √2× injection; N=32/4)* |
| `sim/comparator-decision/records/20261122-123631-a22c816.md` | 2 | `noise-tran` `fs`/−40 °C, post-layout *(historical, pre-#503 √2× injection; N=32/4)* |
| `sim/comparator-decision/records/20261121-033724-4d73da9.md` | 3 | `regen` `tt`/27 °C, schematic (re-qualified; reproduced exactly) |
| `sim/comparator-decision/records/20261121-033832-4d73da9.md` | 3 | `regen` `ss`/−40 °C, schematic (re-qualified; 7/8, the +0.50 mV point NON-DECISION) |
| `sim/comparator-decision/records/20261121-033850-4d73da9.md` | 3 | `regen` `ff`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-033907-4d73da9.md` | 3 | `regen` `sf`/−40 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-033940-4d73da9.md` | 3 | `regen` `sf`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-033955-4d73da9.md` | 3 | `regen` `fs`/−40 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-034048-4d73da9.md` | 3 | `regen` `fs`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261122-123611-a22c816.md` | 3 | `regen` `tt`/27 °C, post-layout — corrected reissue |
| `sim/comparator-decision/records/20261001-232341-e2b808c.md` | 3 | Earlier polarity-aware extracted `ss`/−40 °C rerun, with five non-decisions |
| `sim/comparator-decision/records/20261122-123612-a22c816.md` | 3 | `regen` `ss`/−40 °C, post-layout — corrected reissue; 6/8 with two WRONG-POLARITY points |
| `sim/comparator-decision/records/20261122-123613-a22c816.md` | 3 | `regen` `fs`/125 °C, post-layout — corrected reissue; the slowest corner |
| `sim/comparator-decision/records/20261122-123614-a22c816.md` | 3 | `regen` `ff`/125 °C, post-layout — corrected reissue |
| `sim/comparator-decision/records/20261122-123615-a22c816.md` | 3 | `regen` `sf`/125 °C, post-layout — corrected reissue |
| `sim/comparator-decision/records/20261122-123616-a22c816.md` | 3 | `regen` `fs`/−40 °C, post-layout — corrected reissue |
| `sim/comparator-decision/records/20261122-123617-a22c816.md` | 3 | `regen` `sf`/−40 °C, post-layout — corrected reissue |
| `sim/comparator-decision/records/20261120-224448-059ee87.md` | 4 | `kickback` `tt`/27 °C, schematic (re-qualified; reproduced exactly) |
| `sim/comparator-decision/records/20261121-034500-4d73da9.md` | 4 | `kickback` `ss`/−40 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-033648-4d73da9.md` | 4 | `kickback` `ff`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-034032-4d73da9.md` | 4 | `kickback` `sf`/−40 °C, schematic (re-qualified; the only schematic stretch breach, by 1 %) |
| `sim/comparator-decision/records/20261121-034028-4d73da9.md` | 4 | `kickback` `sf`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-034044-4d73da9.md` | 4 | `kickback` `fs`/−40 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-034103-4d73da9.md` | 4 | `kickback` `fs`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261122-123556-a22c816.md` | 4 | `kickback` `tt`/27 °C, post-layout — corrected reissue |
| `sim/comparator-decision/records/20261122-123559-a22c816.md` | 4 | `kickback` `sf`/−40 °C, post-layout — corrected reissue; the worst corner |
| `sim/comparator-decision/records/20261122-123600-a22c816.md` | 4 | `kickback` `sf`/125 °C, post-layout — corrected reissue; 0.4 % over the stretch figure |
| `sim/comparator-decision/records/20261122-123601-a22c816.md` | 4 | `kickback` `fs`/−40 °C, post-layout — corrected reissue |
| `sim/comparator-decision/records/20261122-123603-a22c816.md` | 4 | `kickback` `fs`/125 °C, post-layout — corrected reissue |
| `sim/comparator-decision/records/20261122-123602-a22c816.md` | 4 | `kickback` `ss`/−40 °C, post-layout — corrected reissue |
| `sim/comparator-decision/records/20261122-123604-a22c816.md` | 4 | `kickback` `ff`/125 °C, post-layout — corrected reissue; now clears the stretch figure (1.9604 mV) |
| `sim/comparator-decision/records/20260916-060139-f1eb978.md` | 4 | `kickback` `tt`/27 °C on the **superseded** DR-001 single-tail design (144.60 mV) — historical context only |
| `sim/comparator-decision/records/20260921-185208-bb32850.md` | 4 | `kickback` `tt`/27 °C after DR-003's soft-clock shaper (85.71 mV) — historical context only |
| `sim/comparator-decision/records/20261121-033635-4d73da9.md` | 5 | `reset` 5-corner screen, schematic (re-qualified) — the \|I(VDD)\| column |
| `sim/comparator-decision/records/20261122-123558-a22c816.md` | 5 | `reset` 5-corner screen, post-layout — corrected reissue; the \|I(VDD)\| column |
| `sim/comparator-decision/records/20261124-014428-353e129.md` | 5 | `power` `tt`/27 °C at 1.8 V, schematic — 3.7727 pJ per decision (batch route, issue #134) |
| `sim/comparator-decision/records/20261124-014445-353e129.md` | 5 | `power` `ss`/-40 °C at 1.8 V, schematic — 4.4926 pJ per decision (batch route, issue #134) |
| `sim/comparator-decision/records/20261124-014507-353e129.md` | 5 | `power` `ff`/125 °C at 1.8 V, schematic — 3.263 pJ per decision (batch route, issue #134) |
| `sim/comparator-decision/records/20261124-014524-353e129.md` | 5 | `power` `sf`/-40 °C at 1.8 V, schematic — 3.3212 pJ per decision (batch route, issue #134) |
| `sim/comparator-decision/records/20261124-014540-353e129.md` | 5 | `power` `sf`/125 °C at 1.8 V, schematic — 3.4619 pJ per decision (batch route, issue #134) |
| `sim/comparator-decision/records/20261124-014559-353e129.md` | 5 | `power` `fs`/-40 °C at 1.8 V, schematic — 4.3202 pJ per decision (batch route, issue #134) |
| `sim/comparator-decision/records/20261124-014619-353e129.md` | 5 | `power` `fs`/125 °C at 1.8 V, schematic — 3.6186 pJ per decision (batch route, issue #134) |
| `sim/comparator-decision/records/20261124-014632-353e129.md` | 5 | `power` `tt`/27 °C at 1.62 V, schematic — 2.4767 pJ per decision (batch route, issue #134) |
| `sim/comparator-decision/records/20261124-014653-353e129.md` | 5 | `power` `tt`/27 °C at 1.98 V, schematic — 5.5066 pJ per decision (batch route, issue #134) |
| `spec/dr-004-support/evaluate_idd_probe.spice` | 5 | the reset/evaluate supply-current probe deck behind DR-004's ~95 µW static figure |
| `sim/comparator-decision/records/20261214-071745-df5881a.md` | 5 | `power` `tt`/27 °C at 1.98 V, post-layout — 414.19 µW |
| `sim/comparator-decision/records/20261214-071749-df5881a.md` | 5 | `power` `ss`/−40 °C at 1.98 V, post-layout — 463.32 µW, the worst case DR-015 grades |
| `sim/comparator-decision/records/20261214-071753-df5881a.md` | 5 | `power` `ff`/125 °C at 1.98 V, post-layout — 372.84 µW |
| `sim/comparator-decision/records/20261214-071757-df5881a.md` | 5 | `power` `sf`/−40 °C at 1.98 V, post-layout — 400.46 µW |
| `sim/comparator-decision/records/20261214-071801-df5881a.md` | 5 | `power` `sf`/125 °C at 1.98 V, post-layout — 388.05 µW |
| `sim/comparator-decision/records/20261214-071804-df5881a.md` | 5 | `power` `fs`/−40 °C at 1.98 V, post-layout — 452.20 µW |
| `sim/comparator-decision/records/20261214-071808-df5881a.md` | 5 | `power` `fs`/125 °C at 1.98 V, post-layout — 396.28 µW |
| `sim/comparator-decision/records/20261214-071812-df5881a.md` | 5 | `power` `tt`/27 °C at 1.98 V, schematic — 550.66 µW (the same point as `20261124-014653-353e129`, reproduced) |
| `sim/comparator-decision/records/20261214-071815-df5881a.md` | 5 | `power` `ss`/−40 °C at 1.98 V, schematic — 671.64 µW, the worst case on either netlist |
| `sim/comparator-decision/records/20261214-071819-df5881a.md` | 5 | `power` `ff`/125 °C at 1.98 V, schematic — 462.84 µW |
| `sim/comparator-decision/records/20261214-071822-df5881a.md` | 5 | `power` `sf`/−40 °C at 1.98 V, schematic — 512.09 µW |
| `sim/comparator-decision/records/20261214-071826-df5881a.md` | 5 | `power` `sf`/125 °C at 1.98 V, schematic — 487.23 µW |
| `sim/comparator-decision/records/20261214-071829-df5881a.md` | 5 | `power` `fs`/−40 °C at 1.98 V, schematic — 651.79 µW |
| `sim/comparator-decision/records/20261214-071833-df5881a.md` | 5 | `power` `fs`/125 °C at 1.98 V, schematic — 511.13 µW |
| `sim/comparator-decision/records/20261214-071836-df5881a.md` | 5 | `power` `tt`/27 °C at 1.8 V, post-layout — 297.12 µW |
| `sim/comparator-decision/records/20261214-071840-df5881a.md` | 5 | `power` `tt`/27 °C at 1.62 V, post-layout — 204.92 µW |
| `spec/decision-records/DR-015-supply-power-at-100mhz.md` | 5 | ratifies the Supply / power row: target ≤ 750 µW, stretch ≤ 500 µW, at the conditions §5 grades |
| `spec/decision-records/DR-002-target-spec-ratification.md` | 1–5 | the ratification disposition every row's Status cell reports |
| `spec/decision-records/DR-004-comparator-preamp-supersession.md` | 1–5 | the topology used in this comparator’s current measurements |
| `spec/decision-records/DR-003-kickback-slew-limited-clock.md` | 4 | the mitigation pass between the two superseded kickback figures above |
| `spec/decision-records/DR-005-full-corner-campaign.md` | 1–4 | the full-corner campaign; ratifies row 3 |
| `spec/decision-records/DR-006-post-layout-noise-headroom-reopened.md` | 2 | re-opens row 2's compliance basis; Amendment 1 re-closes it |
| `spec/decision-records/DR-007-systematic-decision-offset-row.md` | 1 | proposes the decision-referred systematic-offset companion row (the `offset-bisect` records above) |
| `sim/comparator-decision/offset-gain-calibration.py` | 1 | the zero-overdrive gain recomputation behind §1's gain tables (issue #504): re-derives G_to / G_0 / G_free / G_quad and the χ² sampling interval from the extracted records above and their schematic counterparts; no simulation |
| `spec/decision-records/DR-014-zero-overdrive-offset-gain.md` | 1 | **proposed**, awaiting operator ratification: adopts G_0 for the near-zero offset statistic and re-opens row 1's ≤ 8 mV stretch disposition; changes no bound |
