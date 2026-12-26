# sky130-comparator

A dynamic latched comparator on SkyWater sky130 on
[SkyWater sky130](https://github.com/google/skywater-pdk), a 130 nm open CMOS PDK — designed by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the
open-source xschem + ngspice flow.

![fleet burndown](https://raw.githubusercontent.com/2AMLogic/2am/main/fleet-metrics/charts/sky130-comparator.svg)

**Status:** designed (`design/comparator.sch`), laid out
(`layout/comparator.gds`) with DRC/LVS evidence, and all five spec rows are
ratified (Supply / power by
[DR-015](spec/decision-records/DR-015-supply-power-at-100mhz.md), 2026-12-13).
Post-layout re-qualification for the klt 0.10.10 extraction is tracked in
[#603](https://github.com/2AMLogic/sky130-comparator/issues/603). Characterization runs
via the [`repo-script` batch route on the fleet's `sim`
image](sim/comparator-decision/README.md#supported-execution-route-issue-127).
See the [decision records](spec/decision-records/) (latest ratified:
[DR-015](spec/decision-records/DR-015-supply-power-at-100mhz.md)),
[`manifests/design-evidence-tiers.md`](manifests/design-evidence-tiers.md), and
[`WORK_PLAN.md`](WORK_PLAN.md); figures live there, not here.

**For integrators:** [`spec/consumers.md`](spec/consumers.md) is the dated
consumer-compatibility record. It compares the October consumer requirements
with evidence from each campaign and distinguishes
ratified bounds, schematic results and post-layout measurements. Power has been measured on the
klt 0.10.10 layout. The other post-layout rows await re-qualification.

**Built agent-native.** Every specification, decision record, testbench, and
line of documentation here is produced by AI agents working from a ratified
spec and an append-only evidence trail — not human-authored work that agents
merely assisted with. Verification is the product: every claim traces to a
recorded result under PVT corners. Where the agents hit friction with the
open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction is
filed as a public issue against the tool itself, so the fix benefits everyone
using this PDK, not just this repo.

## Why this block, on this PDK

The sky130 leg of the comparator twin set (see sg13g2-comparator for the
program). sky130-sar-adc embeds a comparator this repo characterizes
standalone; at 1.8 V the StrongARM's stacked devices are headroom-tight,
and the regeneration-speed vs offset trade lands differently than at
3.3 V — which is the comparative result the twins exist to surface.

The statistical story depends on what sky130's models actually ship for
mismatch; establishing that (and committing the answer) was the first
result, same as on SG13G2.

## Target specification

The bounds below are original engineering judgment for the sky130 1.8 V
core flavor, not ported numbers; each row states its basis rather than
asserting a bare figure. See [`spec/porting-plan.md`](spec/porting-plan.md) for what *does*
transfer (testbench structure and methodology, not spec numbers) from
[`sky130-sar-adc`](https://github.com/2AMLogic/sky130-sar-adc)'s embedded
comparator work.

History: [DR-002](spec/decision-records/DR-002-target-spec-ratification.md)
(2026-09-16) ratified three of the five rows below (Offset sigma,
Input-referred noise, Kickback) against a real measurement of this repo's
own `design/comparator.sch`, leaving two **DRAFT / OPEN** at that date; that
count is superseded by the DR-003/004/005 chronology below, and the
current per-row status is the table. DR-002 disposes each row's *status*,
not its bound: the four rows it and DR-005 ratified keep their original
DRAFT figures. The one bound that changed is Supply / power's —
[DR-015](spec/decision-records/DR-015-supply-power-at-100mhz.md)
(2026-12-13) replaces its DRAFT figures (target ≤ 50 µW average, stretch
≤ 20 µW, at a clock rate left TBD) after measuring the design, which
leaves no **DRAFT / OPEN** row. See DR-002 for the full per-row reasoning,
including why the Kickback row is ratified as a bound the current design
does **not** meet. [DR-003](spec/decision-records/DR-003-kickback-slew-limited-clock.md)
(2026-09-21, issue #30) is the first kickback-mitigation pass against that
row: a partial improvement (144.60 → 85.71 mV peak at the same measurement
point), with the bound still unmet and the measured alternatives recorded.
[DR-004](spec/decision-records/DR-004-comparator-preamp-supersession.md)
(2026-09-22, issue #34) is the topology-class supersession that closes it: a
static preamplifier ahead of the StrongARM latch, measured **compliant with
the Kickback row at all three graded PVT anchors (1.89 / 1.86 / 1.77 mV at
tt/27 °C, ss/−40 °C, ff/125 °C)** while clearing every other ratified row
and re-anchoring the two DRAFT rows at measured numbers.
[DR-005](spec/decision-records/DR-005-full-corner-campaign.md)
(2026-09-22, issue #41) is the full-corner campaign those records left
open: the remaining four `_mm` mismatch corners plus N=200 offset
campaigns, a regeneration-inclusive noise measurement at three PVT
anchors, the `ff`/`sf`/`fs` decision-time corners, and the `sf`/`fs`
kickback skews — **ratifying the Decision-time row** (four of five rows
now ratified) and recording one new fact against a stretch figure: the
kickback stretch bound (≤ 2 mV) is breached by 1% at `sf`/−40 °C
(2.0208 mV), with the ≤ 5 mV target still cleared at every graded corner.
[DR-015](spec/decision-records/DR-015-supply-power-at-100mhz.md)
(2026-12-13, ratified by the operator) closes the last open row, Supply /
power, at bounds set after measurement: target ≤ 750 µW average, stretch
≤ 500 µW, at 100 MHz, 50 % evaluate duty and 1.62 V to 1.98 V, graded on
the extracted netlist. Its figures are post-layout and live in
[report §5](sim/characterization-report.md#5-supply--power), not here.

Every figure above is measured against `design/comparator.sch`'s netlist.
[Issue #57](https://github.com/2AMLogic/sky130-comparator/issues/57) (T1 item
7) is the first pass that re-measures four of them against the
**parasitics-annotated extraction of the committed layout**, at the `tt`/27 °C
anchor plus `ss`/−40 °C for decision time — the standing layout-stage
re-verification gate DR-002's Open items named. **No ratified target bound is
breached, so no row is re-opened or re-ratified by it.** Two rows now sit over
their *stretch* figures, which the per-row notes below state in full rather
than adjust: **Kickback 1.8902 → 2.6767 mV** (≤ 2 mV stretch; ≤ 5 mV target
cleared 1.87×) and **Input-referred noise 0.5704 → 0.6576 mV rms** (≤ 0.6 mV
stretch; ≤ 1.0 mV target cleared 1.52×). Offset sigma degrades 1.7857 →
2.4446 mV (3σ = 7.33 mV, stretch bound still cleared) and decision time 0.4025
→ 0.5325 ns at `tt`/27 °C (both bounds cleared). A single mechanism — a 2.12×
loss of pick-off gain, from parasitic loading on the preamp outputs plus
PR #55's disclosed load-resistor width delta — drives most of it, and two
genuinely new post-layout facts appear: a 0.6547 mV **systematic**
layout-induced offset (exactly 0 on the symmetric schematic netlist) and a
polarity asymmetry in the sub-20 mV decision. That first pass' coverage was
deliberately narrow — two corners, four of the six sub-commands — and
[#64](https://github.com/2AMLogic/sky130-comparator/issues/64),
[#65](https://github.com/2AMLogic/sky130-comparator/issues/65) and
[#80](https://github.com/2AMLogic/sky130-comparator/issues/80) have since
widened it to every graded corner of `kickback`, `regen` and `noise`, all
five `_mm` corners of `offset`, and a post-layout deck form for `reset` and
`noise-tran`; the notes below say which corners remain unmeasured. The
systematic offset term above is now known to be essentially
process-independent (0.6350–0.6874 mV across all five `_mm` corners, #80;
0.6515–0.6622 mV on the klt 0.8.0 extraction, see the re-qualification note below),
so it is a property of the layout rather than of the `tt_mm` corner. The extraction is pinned to
`klayout-tools==0.10.10` / `klayout==0.30.14` (the pin every other committed
layout envelope carries; this paragraph's figures were measured under
0.6.0 / 0.30.10 on the earlier 0.42 µm-resistor layout and are historical, see
`layout/README.md`), asserted by `layout/extract_pex.py` and gated in CI),
because extracted per-net series resistances are **not** stable across
klt/klayout builds — up to 2.30× apart on this block.

**Re-qualification (2026-11-23, issues
[#179](https://github.com/2AMLogic/sky130-comparator/issues/179) /
[#361](https://github.com/2AMLogic/sky130-comparator/issues/361)).** Every
post-layout figure named above was re-measured with the November campaign
pins — open_pdks `f6eeac7`, ngspice-47, the 0.35 µm layout extracted under
klt 0.8.0 / klayout 0.30.12. The [archived campaign report](sim/characterization-report-klt-0.8.0.md)
retains the measured figures. Schematic regeneration times at +50 mV, kickback peaks,
AC noise estimates and reset currents matched at the reported precision. At
`tt`/27 °C the mismatch-disabled schematic bisection midpoint moved from
−0.0391 to +0.0391 mV, within the 0.1 mV tolerance.
Schematic offset σ rose 27.8–31.3 % across five mismatch
corners at N=16. At N=200 it rose 6.1 % at `tt_mm` and 6.4 % at `ss_mm`.
The PDK and ngspice changed together, so the cause of the shift is unresolved.
Extracted kickback peaks fell 13–15 % across the seven graded corners.
DR-012 compares the campaigns under the existing bounds, tolerances and
status decisions. The current report lists the measured power and the outstanding post-layout rows.
[DR-012](spec/decision-records/DR-012-requalification.md) ·
[Characterization report](sim/characterization-report.md)

| Parameter | Status | Target | Stretch | Basis |
|---|---|---|---|---|
| Offset sigma | **RATIFIED** (DR-002) | ≤ 15 mV, 3σ (input-referred, post-calibration-free) | ≤ 8 mV, 3σ | `run.py offset` measures random mismatch by referring the Monte Carlo pick-off to the input with an ideal-device gain sweep, on `_mm` local-mismatch corners (per-instance `AGAUSS()`); the target applies to 3σ of that distribution, and a same-seed mismatch-disabled control must give zero standard deviation. `run.py offset-bisect` bisects the mismatch-disabled decision boundary. Campaign grids, figures, tables and caveats: [sim/characterization-report.md §1](sim/characterization-report.md#1-offset-sigma). Owning records: [DR-002](spec/decision-records/DR-002-target-spec-ratification.md), [DR-004](spec/decision-records/DR-004-comparator-preamp-supersession.md), [DR-005](spec/decision-records/DR-005-full-corner-campaign.md), [DR-007](spec/decision-records/DR-007-systematic-decision-offset-row.md) (**proposed**). |
| Input-referred noise | **RATIFIED** (DR-002); target-bound compliance basis **RE-OPENED** post-layout by [DR-006](spec/decision-records/DR-006-post-layout-noise-headroom-reopened.md) and **RE-CLOSED** by that record's **Amendment 1** (issue #83) on the regeneration-inclusive `fs`/125 °C measurement. The ≤ 0.6 mV stretch figure stays recorded as breached at four of seven corners on the AC basis (DR-006 Decision 4, unchanged) | ≤ 1.0 mV rms, differential | ≤ 0.6 mV rms, differential | AC `.noise` integrates differential preamp output noise over 1 kHz–1 GHz with VINP driven and VINN at AC ground. `run.py noise-tran` injects independent preamp and latch steering-pair/tail sources on the clocked circuit and omits the cross-coupled PMOS pair’s own regeneration noise. The [DR-006 Amendment 1](spec/decision-records/DR-006-post-layout-noise-headroom-reopened.md) fixed-time estimate samples the gain-calibrated output spread after evaluate, over a different bandwidth from AC ([DR-005, Decision item 3](spec/decision-records/DR-005-full-corner-campaign.md#decision)). Corner comparison, confidence intervals and cross-checks: [report §2](sim/characterization-report.md#2-input-referred-noise). [DR-002](spec/decision-records/DR-002-target-spec-ratification.md) sets the bounds. |
| Decision time vs. overdrive | **RATIFIED** (DR-005; open since DR-002, anchored by DR-004) | ≤ 1.5 ns at 50 mV overdrive, 1.8 V | ≤ 0.8 ns at 50 mV overdrive | `run.py regen` measures the first differential half-supply crossing from evaluate start, counting a decision only if the crossing has the expected sign for the input; both bounds are graded at +50 mV. Overdrive sweeps, corner timings and low-overdrive polarity failures: [sim/characterization-report.md §3](sim/characterization-report.md#3-decision-time-vs-overdrive). Owning records: [DR-002](spec/decision-records/DR-002-target-spec-ratification.md), [DR-004](spec/decision-records/DR-004-comparator-preamp-supersession.md), [DR-005](spec/decision-records/DR-005-full-corner-campaign.md), [DR-007](spec/decision-records/DR-007-systematic-decision-offset-row.md) (**proposed**). |
| Kickback | **RATIFIED (bound); design COMPLIANT at all three graded PVT anchors** (DR-002; pass 1: DR-003; topology pass: DR-004) | ≤ 5 mV disturbance into a 1 kΩ source impedance at the input nodes, single decision edge | ≤ 2 mV | Original testbench (`run.py kickback`) measures peak disturbance on a single decision edge with a 1 kΩ series resistance at each input; every run carries a zero-impedance `ideal` negative control whose peak must be ≤ 1 nV. Corner results and stretch outcomes: [report §4](sim/characterization-report.md#4-kickback). Owning records: [DR-002](spec/decision-records/DR-002-target-spec-ratification.md), [DR-003](spec/decision-records/DR-003-kickback-slew-limited-clock.md), [DR-004](spec/decision-records/DR-004-comparator-preamp-supersession.md), [DR-005](spec/decision-records/DR-005-full-corner-campaign.md). |
| Supply / power | **RATIFIED** (DR-015, 2026-12-13 — bounds set after measurement; T1 item 5 grades them from [`report-power-klt-0.10.10.json`](sim/comparator-decision/klt-t1/report-power-klt-0.10.10.json)) | 1.8 V ±10% core supply (`nfet_01v8`/`pfet_01v8`); ≤ 750 µW average (7.5 pJ per decision) | ≤ 500 µW average (5.0 pJ per decision) | sky130 ships no complementary 3.3 V enhancement device pair (only `nfet_03v3_nvt`, a native NMOS with no PMOS partner) — confirmed against the installed `sky130_fd_pr` model library, per sky130-sar-adc's `spec/decision-records/DR-001-supply-flavor-scope.md` — so the 1.8 V core flavor is the only complementary-CMOS option at this node, consistent with `CLAUDE.md`'s "1.8 V headroom is the design constraint". Conditions, all part of the bound: a 100 MHz clock at 50 % evaluate duty, one decision per period; +10 mV differential input about a 0.9 V common mode, 10 fF on each output; 1.62 V to 1.98 V supply, over the seven graded PVT corners. `run.py power` integrates the energy the supply delivers over complete settled clock periods (`E = -VDD * integral(i(Vdd) dt)`, first 3 of 8 periods excluded) and averages the retained periods; DR-015 grades the extracted netlist and reports the schematic figure beside it. The bounds describe what the DR-004 static-preamplifier topology costs and guard against regressions: its ~95 µW reset current alone is above the DRAFT figures DR-015 replaced. Worst case, both netlists, and the wire-resistance sensitivity behind their gap: [report §5](sim/characterization-report.md#5-supply--power). Owning records: [DR-002](spec/decision-records/DR-002-target-spec-ratification.md), [DR-004](spec/decision-records/DR-004-comparator-preamp-supersession.md), [DR-015](spec/decision-records/DR-015-supply-power-at-100mhz.md). |

**Statistical basis, stated once for the table.** sky130's `_mm` local-mismatch
corners enable real per-instance `AGAUSS()` device-mismatch terms (not a
global-process-only fallback) — the "strong" statistical story named in
`CLAUDE.md`'s "Statistical basis first" principle is available on this PDK,
and is now exercised (not merely planned) against this repo's own design,
per the ratified Offset sigma row above.

**Ratification status.** Per-row status lives in the table above and is not
restated here. The rows were ratified by decision record:
[DR-002](spec/decision-records/DR-002-target-spec-ratification.md) (Offset
sigma, Input-referred noise, Kickback),
[DR-005](spec/decision-records/DR-005-full-corner-campaign.md) (Decision
time vs. overdrive) and
[DR-015](spec/decision-records/DR-015-supply-power-at-100mhz.md) (Supply /
power); no row is **DRAFT / OPEN**. DR-015 is the one record that changed a
numeric bound from the original DRAFT figures; the other four rows' bounds
are unchanged. `spec/README.md` documents when a DR is required (whenever
this table is set, changed, or scoped) and how to write one. See issue
[#3](https://github.com/2AMLogic/sky130-comparator/issues/3) for the honest
gap-to-T1 checklist this table's ratification status feeds.

## License

Apache-2.0.
