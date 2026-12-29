# Characterization report — sky130-comparator

T1 item 8 aggregates the measurements available for the current schematic and
the klt 0.10.10 / KLayout 0.30.14 extraction. The extracted DUT is
`layout/comparator.pex.spice`, SHA-256
`187f848aafdd42b4e8a16a1bb1ad21fbd9aef9c6e79d6dcf6d2e265e5b0acb74`.
The schematic measurements use ngspice 47 and sky130A at open_pdks
`f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.

| Ratified target-spec row | Target | Stretch | Schematic result | Current extracted result |
|---|---|---|---|---|
| Offset sigma | ≤ 15 mV, 3σ | ≤ 8 mV, 3σ | At N=200, 3σ is 6.9592 mV at tt_mm and 7.1346 mV at ss_mm | Awaiting calibration, controls and mismatch populations. DR-014’s gain convention is proposed |
| Input-referred noise | ≤ 1.0 mV rms differential | ≤ 0.6 mV rms | Fixed-time transient pick-off up to 0.1554 mV at the three measured corners | Awaiting AC and clocked transient measurements |
| Decision time at +50 mV | ≤ 1.5 ns | ≤ 0.8 ns | Worst of seven corners is 0.5375 ns | Awaiting seven regeneration sweeps |
| Kickback into 1 kΩ | ≤ 5 mV | ≤ 2 mV | Worst of seven corners is 2.0208 mV | Awaiting seven kickback sweeps |
| Supply / power | ≤ 750 µW average | ≤ 500 µW | 671.64 µW worst case | 461.78 µW worst case, 1.62× margin to target |

The 38 predecessor-linked characterization measurements, the eight offset
calibration and Monte Carlo legs, and both derived yields are tracked in
[#603](https://github.com/2AMLogic/sky130-comparator/issues/603). The
[archived klt 0.8.0 report](characterization-report-klt-0.8.0.md) retains
the earlier post-layout tables, confidence limits, circuit-model caveats
and links to their append-only records.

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

At 1.8 V and 27 °C, referring the same 16 schematic draws through the
measured 0 to +1 mV gain gives 3σ of 6.5433–6.7008 mV across the five
corners. DR-014 proposes this gain convention. Its extracted comparison
used the klt 0.8.0 layout. The current extracted offset still awaits
measurement. [DR-014](../spec/decision-records/DR-014-zero-overdrive-offset-gain.md)
and [archived gain analysis](characterization-report-klt-0.8.0.md#1-offset-sigma)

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

### Schematic decision boundary

The mismatch-disabled bisection at tt/27 °C found a decision flip at
+0.0391 mV. At ss/−40 °C it found a non-decision band from −0.8203 to
+0.8203 mV. This measures the systematic decision offset separately from
the random mismatch statistic. The corresponding post-layout bisections
are part of the open campaign. [DR-007](../spec/decision-records/DR-007-systematic-decision-offset-row.md)

| Corner | Schematic record |
|---|---|
| tt/27 °C | `sim/comparator-decision/records/20261121-080004-4d73da9.md` |
| ss/−40 °C | `sim/comparator-decision/records/20261121-080454-4d73da9.md` |

## 2. Input-referred noise

DR-002 sets the target at ≤ 1.0 mV rms differential and the stretch at
≤ 0.6 mV. DR-006 Amendment 1 specifies the fixed-time transient pick-off for
post-layout target compliance. The new layout awaits that measurement,
including the fs/125 °C closure corner.
[DR-006 Amendment 1](../spec/decision-records/DR-006-post-layout-noise-headroom-reopened.md)

### AC estimate from the loop-broken preamp

These schematic values are ngspice’s integrated `inoise_total` over
1 kHz–1 GHz. With the historical √2 scaling, the tt estimate was 0.5704 mV rms.

| Corner | Unscaled AC estimate (mV rms) | Schematic record |
|---|---|---|
| tt/27 °C | 0.4034 | `sim/comparator-decision/records/20261121-033551-4d73da9.md` |
| ss/−40 °C | 0.3294 | `sim/comparator-decision/records/20261121-094511-4d73da9.md` |
| ff/125 °C | 0.5247 | `sim/comparator-decision/records/20261121-100659-4d73da9.md` |

### Transient noise on the clocked circuit (`noise-tran`)

The [runner](comparator-decision/noise_tran.py) sorts 1,000 bootstrap estimates
of pick-off σ and takes the 50th and 950th in that order. The archived
endpoints therefore span the 5th to 95th percentiles, a central 90 %
bootstrap interval. The measurement records label those endpoints “95% CI”.

| Corner | Provenance | Pick-off σ (mV) | Central 90 % bootstrap interval (mV) | N (pick-off) | Final-decision cross-check | Record |
|---|---|---|---|---|---|---|
| `tt`/27 °C | schematic | 0.1457 | [0.1322, 0.1585] | 128 | 0.1401 mV — agrees | `sim/comparator-decision/records/20261121-091933-4d73da9.md` |
| `ss`/−40 °C | schematic | 0.1292 | [0.1144, 0.1416] | 128 | not measurable (every pair degenerate — 128 unresolved decisions at each amplitude, 256 in total) | `sim/comparator-decision/records/20261121-094511-4d73da9.md` |
| `ff`/125 °C | schematic | 0.1554 | [0.1410, 0.1688] | 128 | 0.1693 mV — agrees | `sim/comparator-decision/records/20261121-100659-4d73da9.md` |

The pick-off estimates describe the injected preamp and latch steering-pair
and tail sources. The model omits the cross-coupled and reset PMOS noise.
The post-layout bootstrap intervals and decision-transition cross-checks
for the previous circuit are in the [archived noise section](characterization-report-klt-0.8.0.md#2-input-referred-noise).

## 3. Decision time vs. overdrive

- **Status**: RATIFIED by [DR-005](../spec/decision-records/DR-005-full-corner-campaign.md) (open since DR-002, anchored by DR-004).
- **Bounds**: target ≤ 1.5 ns at 50 mV overdrive, 1.8 V; stretch ≤ 0.8 ns at 50 mV.
- **Method.** For each overdrive, `run.py regen` times the first sample after
  evaluate starts at which the magnitude of the differential output exceeds
  half the supply (0.9 V). The decision is correct only if the sign of
  `V(outp) − V(outn)` at that crossing matches the sign of the applied input.
  An opposite-sign crossing is a wrong-polarity decision. If neither sign
  crosses within 40 ns, the result is a non-decision. Both bounds use +50 mV.

| Corner | Schematic decision time at +50 mv | Schematic record |
|---|---|---|
| `tt`/27 °C | 0.4025 ns | `sim/comparator-decision/records/20261121-033724-4d73da9.md` |
| `ss`/−40 °C | 0.3575 ns | `sim/comparator-decision/records/20261121-033832-4d73da9.md` |
| `ff`/125 °C | 0.4975 ns | `sim/comparator-decision/records/20261121-033850-4d73da9.md` |
| `sf`/−40 °C | 0.3475 ns | `sim/comparator-decision/records/20261121-033907-4d73da9.md` |
| `sf`/125 °C | 0.4725 ns | `sim/comparator-decision/records/20261121-033940-4d73da9.md` |
| `fs`/−40 °C | 0.3725 ns | `sim/comparator-decision/records/20261121-033955-4d73da9.md` |
| `fs`/125 °C | 0.5375 ns | `sim/comparator-decision/records/20261121-034048-4d73da9.md` |

## 4. Kickback

- **Status**: bound RATIFIED by [DR-002](../spec/decision-records/DR-002-target-spec-ratification.md) (as a bound the then-current design did **not** meet); design first measured compliant by [DR-004](../spec/decision-records/DR-004-comparator-preamp-supersession.md); PVT set completed by DR-005.
- **Bounds**: target ≤ 5 mV disturbance into a 1 kΩ source impedance at the input nodes on a single decision edge; stretch ≤ 2 mV.
- **Method**: `run.py kickback` — `VINP`/`VINN` biased at `VCM` through an explicit 1 kΩ series resistor each (`loaded`), held at DC at `VCM` ±25 mV (a fixed 50 mV differential input overdrive, no input transient); the clock makes the one reset→evaluate transition; peak absolute deviation from each node's own settled pre-edge value. A zero-impedance `ideal` control must collapse to (numerically) zero, or the measurement is not isolating a source-impedance-dependent effect at all.

| Corner | Schematic peak loaded disturbance | Schematic record |
|---|---|---|
| `tt`/27 °C | 1.8902 mV | `sim/comparator-decision/records/20261120-224448-059ee87.md` |
| `ss`/−40 °C | 1.8605 mV | `sim/comparator-decision/records/20261121-034500-4d73da9.md` |
| `ff`/125 °C | 1.7677 mV | `sim/comparator-decision/records/20261121-033648-4d73da9.md` |
| `sf`/−40 °C | 2.0208 mV | `sim/comparator-decision/records/20261121-034032-4d73da9.md` |
| `sf`/125 °C | 1.7837 mV | `sim/comparator-decision/records/20261121-034028-4d73da9.md` |
| `fs`/−40 °C | 1.8408 mV | `sim/comparator-decision/records/20261121-034044-4d73da9.md` |
| `fs`/125 °C | 1.6091 mV | `sim/comparator-decision/records/20261121-034103-4d73da9.md` |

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

The schematic column uses the seven 1.98 V points from issue #568
(`df5881aa`). The extracted column and the two lower supply points use
the re-qualified runs at `9ed3d26c`. Both batches used
`sim/comparator-decision/power-batch.sh`, ngspice 47 and sky130A
`f6eeac7dad08`. The extracted DUT hash and record mapping are documented
in [the T1 evidence provenance](comparator-decision/klt-t1/README.md#provenance).
Every point runs at DR-015's
conditions (10 ns period, 50 % evaluate duty, +10 mV about the nominal
VCM = 0.9 V, 10 fF per output; first 3 of 8 periods excluded) and passes the
sum and 1 % convergence self-checks. Energy per decision is the mean energy
per retained period; one decision is made per period.

| Corner | Extracted E/decision (pJ) | Extracted P_avg (µW) | Schematic E/decision (pJ) | Schematic P_avg (µW) | Extracted / schematic | Extracted record | Schematic record |
|---|---|---|---|---|---|---|---|---|
| `tt`/27 °C | 4.138 | 413.80 | 5.5066 | 550.66 | 0.751 | `sim/comparator-decision/records/20261226-051454-9ed3d26.md` | `sim/comparator-decision/records/20261214-071812-df5881a.md` |
| `ss`/−40 °C | **4.6178** | **461.78** | **6.7164** | **671.64** | **0.688** | `sim/comparator-decision/records/20261226-051458-9ed3d26.md` | `sim/comparator-decision/records/20261214-071815-df5881a.md` |
| `ff`/125 °C | 3.7285 | 372.85 | 4.6284 | 462.84 | 0.806 | `sim/comparator-decision/records/20261226-051502-9ed3d26.md` | `sim/comparator-decision/records/20261214-071819-df5881a.md` |
| `sf`/−40 °C | 4.014 | 401.40 | 5.1209 | 512.09 | 0.784 | `sim/comparator-decision/records/20261226-051506-9ed3d26.md` | `sim/comparator-decision/records/20261214-071822-df5881a.md` |
| `sf`/125 °C | 3.8787 | 387.87 | 4.8723 | 487.23 | 0.796 | `sim/comparator-decision/records/20261226-051510-9ed3d26.md` | `sim/comparator-decision/records/20261214-071826-df5881a.md` |
| `fs`/−40 °C | 4.5083 | 450.83 | 6.5179 | 651.79 | 0.692 | `sim/comparator-decision/records/20261226-051514-9ed3d26.md` | `sim/comparator-decision/records/20261214-071829-df5881a.md` |
| `fs`/125 °C | 3.9552 | 395.52 | 5.1113 | 511.13 | 0.774 | `sim/comparator-decision/records/20261226-051518-9ed3d26.md` | `sim/comparator-decision/records/20261214-071833-df5881a.md` |

Supply range, extracted netlist at `tt`/27 °C. Power rises with supply, so
the 1.98 V points above bound the range.

| Supply | E/decision (pJ) | reset (pJ) | evaluate (pJ) | P_avg (µW) | Record |
|---|---|---|---|---|---|
| 1.62 V | 2.0568 | 0.67886 | 1.3779 | 205.68 | `sim/comparator-decision/records/20261226-051550-9ed3d26.md` |
| 1.8 V | 2.9755 | 0.8853 | 2.0902 | 297.55 | `sim/comparator-decision/records/20261226-051547-9ed3d26.md` |
| 1.98 V | 4.138 | 1.1249 | 3.0131 | 413.80 | `sim/comparator-decision/records/20261226-051454-9ed3d26.md` |

Reading, against the two DR-015 figures:

- **Target (≤ 750 µW): met** on both netlists at every graded corner, at
  1.98 V where power peaks. Worst case `ss`/−40 °C: 461.78 µW extracted
  (1.62× margin) and 671.64 µW schematic (1.12×).
- **Stretch (≤ 500 µW): met on the extracted netlist only.** All seven
  extracted corners clear it (worst 461.78 µW, 1.08×). The schematic
  netlist breaches it at five of seven, by up to 34 % (`ss`/−40 °C
  671.64 µW); only `ff`/125 °C (462.84 µW) and `sf`/125 °C (487.23 µW)
  clear it.
- **The gap between the netlists is modelled wire resistance.** `klt
  extract` lumps each net's series resistance per device terminal, and that
  resistance limits the latch current, mostly on signal nets. DR-015's
  sensitivity runs removed all interconnect series resistance from the
  earlier extraction. Its worst case rose from 463 to 663 µW, within 2 % of the
  schematic 672 µW, while removing the supply nets' resistance alone moves
  it only to 473 µW. The extracted figure is therefore only as good as that
  model. No distributed-resistance extraction has been run; if one is run
  and the extracted power rises, this row is graded again
  ([DR-015](../spec/decision-records/DR-015-supply-power-at-100mhz.md) Consequences).
- **The T1 item-5 envelope measures the same thing.** One `klt sim` batch job
  over the same seven extracted corners, `sim/comparator-decision/klt-t1/report-power-klt-0.10.10.json`,
  grades a single average-delivered-power card against the 750 µW target:
  worst case 461.816 µW at `ss`/−40 °C, and every corner within 0.05 % of the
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

The post-layout reset screen on the new DUT is pending. The schematic
reset record's current column is a reset-integrity check.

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
  corner on both netlists**: worst case 461.78 µW extracted and 671.64 µW
  schematic (`ss`/−40 °C, 1.98 V) against ≤ 750 µW, at 100 MHz, 50 %
  evaluate duty, +10 mV and 10 fF per output.
- **The stretch holds on the extracted netlist only** (461.78 µW against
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

## Coverage

Post-layout power covers the seven graded 1.98 V corners and the two
lower supply points at tt/27 °C. Offset, input-referred noise, decision
time, kickback and the reset screen await re-qualification on this DUT.
The historical report includes the earlier coverage matrix and SAR-ADC
prior-art comparison. [Campaign tracker](https://github.com/2AMLogic/sky130-comparator/issues/603)

## Freshness enforcement

The item 8 command checks the report and its indexed files against their
pins and checks the DUT identity of each indexed post-layout measurement.
After adding a successor, update the table and its index and run the
following checks before regenerating signoff.

```sh
python3 scripts/characterization-envelope.py --update
python3 scripts/characterization-envelope.py
python3 scripts/characterization-envelope.py --selftest
```

## Evidence index

| Artifact | Row(s) | What it carries |
|---|---|---|
| `sim/comparator-decision/records/20261121-073855-4d73da9.md` | 1 | `offset` N=16 `tt_mm`/27 °C, schematic (re-qualified: σ 1.7857 → 2.3027 mV) |
| `sim/comparator-decision/records/20261121-074337-4d73da9.md` | 1 | `offset` N=16 `ss_mm`/27 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-074654-4d73da9.md` | 1 | `offset` N=16 `ff_mm`/27 °C, schematic (re-qualified; the lowest schematic corner) |
| `sim/comparator-decision/records/20261121-075012-4d73da9.md` | 1 | `offset` N=16 `sf_mm`/27 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-075327-4d73da9.md` | 1 | `offset` N=16 `fs_mm`/27 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-082755-4d73da9.md` | 1 | `offset` N=200 `tt_mm`/27 °C, schematic (re-qualified; now agrees with N=16 to 0.7 %) |
| `sim/comparator-decision/records/20261121-085613-4d73da9.md` | 1 | `offset` N=200 `ss_mm`/27 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-080004-4d73da9.md` | 1 | `offset-bisect` `tt`/27 °C, schematic — decision flip +0.0391 mV (the DR-007 / #66 counterfactual) |
| `sim/comparator-decision/records/20261121-080454-4d73da9.md` | 1 | `offset-bisect` `ss`/−40 °C, schematic — no single flip; non-decision band [−0.8203, +0.8203] mV |
| `sim/comparator-decision/records/20261121-033551-4d73da9.md` | 2 | `noise` AC `tt`/27 °C, schematic (re-qualified; reproduced exactly) |
| `sim/comparator-decision/records/20261121-091933-4d73da9.md` | 2 | `noise-tran` `tt`/27 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-094511-4d73da9.md` | 2 | `noise-tran` `ss`/−40 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-100659-4d73da9.md` | 2 | `noise-tran` `ff`/125 °C, schematic (re-qualified; fell past its superseded record's CI) |
| `sim/comparator-decision/records/20261121-033724-4d73da9.md` | 3 | `regen` `tt`/27 °C, schematic (re-qualified; reproduced exactly) |
| `sim/comparator-decision/records/20261121-033832-4d73da9.md` | 3 | `regen` `ss`/−40 °C, schematic (re-qualified; 7/8, the +0.50 mV point NON-DECISION) |
| `sim/comparator-decision/records/20261121-033850-4d73da9.md` | 3 | `regen` `ff`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-033907-4d73da9.md` | 3 | `regen` `sf`/−40 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-033940-4d73da9.md` | 3 | `regen` `sf`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-033955-4d73da9.md` | 3 | `regen` `fs`/−40 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-034048-4d73da9.md` | 3 | `regen` `fs`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261120-224448-059ee87.md` | 4 | `kickback` `tt`/27 °C, schematic (re-qualified; reproduced exactly) |
| `sim/comparator-decision/records/20261121-034500-4d73da9.md` | 4 | `kickback` `ss`/−40 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-033648-4d73da9.md` | 4 | `kickback` `ff`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-034032-4d73da9.md` | 4 | `kickback` `sf`/−40 °C, schematic (re-qualified; the only schematic stretch breach, by 1 %) |
| `sim/comparator-decision/records/20261121-034028-4d73da9.md` | 4 | `kickback` `sf`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-034044-4d73da9.md` | 4 | `kickback` `fs`/−40 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-034103-4d73da9.md` | 4 | `kickback` `fs`/125 °C, schematic (re-qualified) |
| `sim/comparator-decision/records/20261121-033635-4d73da9.md` | 5 | `reset` 5-corner screen, schematic (re-qualified) — the \|I(VDD)\| column |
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
| `sim/comparator-decision/records/20261226-051454-9ed3d26.md` | 5 | `power` `tt`/27 °C at 1.98 V, post-layout — 413.80 µW |
| `sim/comparator-decision/records/20261226-051458-9ed3d26.md` | 5 | `power` `ss`/−40 °C at 1.98 V, post-layout — 461.78 µW, the worst case DR-015 grades |
| `sim/comparator-decision/records/20261226-051502-9ed3d26.md` | 5 | `power` `ff`/125 °C at 1.98 V, post-layout — 372.85 µW |
| `sim/comparator-decision/records/20261226-051506-9ed3d26.md` | 5 | `power` `sf`/−40 °C at 1.98 V, post-layout — 401.40 µW |
| `sim/comparator-decision/records/20261226-051510-9ed3d26.md` | 5 | `power` `sf`/125 °C at 1.98 V, post-layout — 387.87 µW |
| `sim/comparator-decision/records/20261226-051514-9ed3d26.md` | 5 | `power` `fs`/−40 °C at 1.98 V, post-layout — 450.83 µW |
| `sim/comparator-decision/records/20261226-051518-9ed3d26.md` | 5 | `power` `fs`/125 °C at 1.98 V, post-layout — 395.52 µW |
| `sim/comparator-decision/records/20261214-071812-df5881a.md` | 5 | `power` `tt`/27 °C at 1.98 V, schematic — 550.66 µW (the same point as `20261124-014653-353e129`, reproduced) |
| `sim/comparator-decision/records/20261214-071815-df5881a.md` | 5 | `power` `ss`/−40 °C at 1.98 V, schematic — 671.64 µW, the worst case on either netlist |
| `sim/comparator-decision/records/20261214-071819-df5881a.md` | 5 | `power` `ff`/125 °C at 1.98 V, schematic — 462.84 µW |
| `sim/comparator-decision/records/20261214-071822-df5881a.md` | 5 | `power` `sf`/−40 °C at 1.98 V, schematic — 512.09 µW |
| `sim/comparator-decision/records/20261214-071826-df5881a.md` | 5 | `power` `sf`/125 °C at 1.98 V, schematic — 487.23 µW |
| `sim/comparator-decision/records/20261214-071829-df5881a.md` | 5 | `power` `fs`/−40 °C at 1.98 V, schematic — 651.79 µW |
| `sim/comparator-decision/records/20261214-071833-df5881a.md` | 5 | `power` `fs`/125 °C at 1.98 V, schematic — 511.13 µW |
| `sim/comparator-decision/records/20261226-051547-9ed3d26.md` | 5 | `power` `tt`/27 °C at 1.8 V, post-layout — 297.55 µW |
| `sim/comparator-decision/records/20261226-051550-9ed3d26.md` | 5 | `power` `tt`/27 °C at 1.62 V, post-layout — 205.68 µW |
| `sim/comparator-decision/klt-t1/report-power-klt-0.10.10.json` | 5 | Seven-corner power envelope graded by item 5 |
| `spec/decision-records/DR-015-supply-power-at-100mhz.md` | 5 | ratifies the Supply / power row: target ≤ 750 µW, stretch ≤ 500 µW, at the conditions §5 grades |
| `spec/decision-records/DR-002-target-spec-ratification.md` | 1–5 | the ratification disposition every row's Status cell reports |
| `spec/decision-records/DR-004-comparator-preamp-supersession.md` | 1–5 | the topology used in this comparator’s current measurements |
| `spec/decision-records/DR-003-kickback-slew-limited-clock.md` | 4 | the original kickback mitigation and soft-clock shaper |
| `spec/decision-records/DR-005-full-corner-campaign.md` | 1–4 | the full-corner campaign; ratifies row 3 |
| `spec/decision-records/DR-006-post-layout-noise-headroom-reopened.md` | 2 | re-opens row 2's compliance basis; Amendment 1 re-closes it |
| `spec/decision-records/DR-007-systematic-decision-offset-row.md` | 1 | proposes the decision-referred systematic-offset companion row (the `offset-bisect` records above) |
| `sim/comparator-decision/offset-gain-calibration.py` | 1 | Recomputes the schematic N=16 spreads at the proposed gain from the five indexed schematic records |
| `spec/decision-records/DR-014-zero-overdrive-offset-gain.md` | 1 | Proposed gain convention for the offset stretch reading |
