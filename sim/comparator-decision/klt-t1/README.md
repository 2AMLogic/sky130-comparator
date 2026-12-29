# klt-t1/ — T1 items 5 and 6 evidence (issue #188)

The `klt sim` envelopes and `klt yield` reports that make T1 item 5 ("full
corner verification vs a ratified spec") and item 6 ("statistical claims
carry Monte Carlo evidence") **gradeable** for this block. Everything here
was produced by real tool runs on the batch fleet (`klt sim`, backend
`batch`, `--wait-for-capacity 600`) and by `klt yield`/`klt yield-samples`
over those runs' committed reports — nothing is hand-assembled. The requests,
bodies and yield inputs are owned by
[`scripts/t1-items56-envelope.py`](../../../scripts/t1-items56-envelope.py):
`--write` regenerates them byte-for-byte from `run.py`'s own deck builders,
`--check` fails on any drift (including a moved DUT fragment, via the sha256
each body header records), and `--selftest` is the hermetic negative-control
suite for that gate.

This directory follows `sim/`'s append-only evidence convention: the
committed reports are never edited; a re-run writes a new report and the
manifest citation moves with it.

## Row map (the manifest's declared `spec_rows`)

| Row id | Spec row (top-level README) | Item | Disposition |
| --- | --- | --- | --- |
| `t_dec` | Decision time vs. overdrive (DR-005) | 5 | covered by `report-regen.json` |
| `kickback` | Kickback (DR-002) | 5 | covered by `report-kickback.json` |
| `noise_ir_ac` | Input-referred noise, AC corner-spread basis (DR-002) | 5 | covered by `report-noise.json` |
| `power` | Supply / power (DR-015) | 5 | covered by `report-power-klt-0.10.10.json` (extracted DUT at 1.98 V, the top of the ratified supply range) |
| `offset_sigma` | Offset sigma, schematic-DUT MC (DR-002/DR-005) | 6 | covered by `yield/report-tt_mm.json` + `yield/report-ss_mm.json` |
| `offset_sigma_extracted` | Offset sigma, extracted-DUT N=200 sub-case | 6 | gap until the new extracted body is measured ([#603](https://github.com/2AMLogic/sky130-comparator/issues/603)); [#412](https://github.com/2AMLogic/sky130-comparator/issues/412) measured the previous extraction |
| `noise_ir_tran` | Input-referred noise, regeneration-inclusive basis (DR-006 Amdt 1) | 6 | **justified gap**: waiting on [klayout-tools#7762](https://github.com/2AMLogic/klayout-tools/issues/7762) — see [`gaps/noise-tran.md`](gaps/noise-tran.md) |

The Input-referred noise row is deliberately split across the two items the
way the issue's row map directs: its corner-spread (AC) half is a
deterministic per-corner figure (item 5), its regeneration-inclusive half is
a sample statistic (item 6). No other ratified row carries a sigma or yield
bound beyond Offset sigma.

## Item 5 — four `klt sim` envelopes over the seven graded corners

All four requests run exactly the seven graded PVT points (tt/27, ss/−40,
ff/125, sf/±, fs/±) via the top-level `exclude` mechanism, with the
ratified **target** bound as a graded `limits` entry and the row id in
`spec_row`, so `klt signoff` derives each row's coverage from the envelope
itself (`row_sources: "derived"`), not from the manifest's say-so. Stretch
figures are not compliance requirements and are compared in prose only.

- **`report-regen.json`** (request `regen-request.json`, body
  `bodies/regen-body.spice` = `run.py::_regen_deck` at +50 mV, machinery
  stripped). The measurement is a single `.meas` TRIG/TARG card: decision
  time from the clock's 50 % point (`v(CLK)` crossing 0.9 V) to the output
  difference crossing ±0.9 V. **Convention difference vs the committed
  records, stated not hidden:** the records measure from the evaluate-edge
  *start* (ramp end, 5.1 ns); this envelope measures from the clock's 50 %
  point (5.05 ns), so its figures are one half rise-time (50 ps) larger by
  construction. A second, ungraded `t_dec_abs` measurement carries the
  absolute crossing time, which bridges to the records' convention directly.
  Worst corner `fs`/125 °C: **0.5829 ns** against ≤ 1.5 ns (2.57× margin).
- **`report-kickback.json`** (loaded variant, 1 kΩ source impedance). The
  peak disturbance is measured **in-deck** as
  `MAX par('abs(v(VINx) − Vquiet)*1000')` per input node — the quiet
  reference is the ideal source value, which pre-edge is exact (no static
  current flows through the source resistor). Worst node/corner:
  `VINN` at `sf`/−40 °C **2.0208 mV** against ≤ 5 mV (2.48×) — the same
  figure the committed schematic record quotes at that corner. The `ideal`
  zero-impedance control variant is not re-run here: every committed kickback
  record carries it collapsing to exactly 0.0000 mV (append-only records
  `20261122-123556-a22c816.md` … `.../20261122-123604-a22c816.md`).
- **`report-noise.json`** (body = `run.py::_noise_deck`'s loop-broken DR-004
  preamp sub-model). Graded measurement is the `expr`
  `inoise_total*sqrt(2)*1000` — ngspice's own band-integrated input-referred
  total over the swept 1 kHz–1 GHz band, ×√2 for the differential estimate,
  the same arithmetic the committed AC records use. A second, ungraded
  `measurements[].noise` band entry cross-checks it through klt's own
  integrator; on the `dec 20` grid the two agree only to ~2 % (klt's band
  value is a trapezoid approximation on a log-spaced grid; the graded value
  is ngspice's own integral, which is also what the records quote). Worst
  corner `fs`/125 °C: **0.8057 mV** against ≤ 1.0 mV (1.24×). This is the
  row's conservative lower-bound basis; the regeneration-inclusive basis and
  its DR-006 history are the item-6 gap above.
- **`report-power-klt-0.10.10.json`** (request `power-request.json`, body
  `bodies/power-body-extracted.spice` = `run.py::_power_deck` with
  `--dut extracted`, machinery stripped). Re-measured on the klt 0.10.10
  extraction (issue #594); `report-power.json` is the same leg on the klt
  0.8.0 extraction and is kept, uncited. The row is
  [DR-015](../../../spec/decision-records/DR-015-supply-power-at-100mhz.md)'s:
  ≤ 750 µW average at a 100 MHz clock, 50 % evaluate duty, +10 mV about
  0.9 V, 10 fF per output, over 1.62–1.98 V, graded on the extracted
  netlist. The request runs at the top of that range, 1.98 V, where power
  peaks. The measurement is one card,
  `.meas tran power AVG par('-vdd_val*i(vdd)*1e6') FROM=40n TO=90n`: the
  average power the supply delivers over `[t0 + settle·P, t0 + n·P)`, the
  union of the periods `power.py` retains (first 3 of 8 excluded; `t0` is
  the first rising clock edge's start, one period in). An average over
  that span is `power.py`'s mean period energy per period, because the
  integral is additive across periods. The deck, the window and the
  transient stop are read from `power.py`, never spelled in the generator.
  **What the card does not re-check.** `power.py`'s per-period convergence
  and reset + evaluate = period self-checks live in the committed records;
  both the envelope check and the T1 signoff gate open the report cited by
  the manifest. Its measured netlist hash and provenance pin must match
  the staged power body. Each of the seven corner records must identify
  the current extracted DUT and agree with the report within `power.py`'s
  1 % convergence tolerance. A
  `plausible_range` floor of 0 stands in for `power.py`'s SIGN check, so a
  sign error grades inconclusive instead of passing a one-sided maximum.
  Worst corner `ss`/−40 °C: **461.816 µW** against ≤ 750 µW (1.62× margin).
  Every corner is within 0.05 % of its record
  (`../records/20261226-051454-9ed3d26.md` … `../records/20261226-051518-9ed3d26.md`;
  the widest gap is 4.4e−4 relative, at `ff`/125 °C). Against the klt 0.8.0
  extraction no corner moved by more than 0.33 %. The stretch
  (≤ 500 µW) is not graded here; the
  [characterization report §5](../../characterization-report.md#5-supply--power)
  compares it in prose, where it holds on this netlist at every corner.

## Item 6 — offset sigma as `klt yield` reports over a fresh N=200 campaign

The committed offset campaigns persist **summary statistics only** (records
+ 19-line ngspice log stubs under `mc-draws/`), so no sample-set document
could be derived from them without inventing numbers — the issue's "from the
committed Monte Carlo samples" premise does not hold on the ground. What this
directory does instead is re-run the campaign **as `klt sim` `monte_carlo`
requests** (the route the `klt-pilot` notes established for the deterministic
benches, extended here to the pick-off statistic), which makes the per-draw
values themselves committed, klt-native evidence:

1. **Calibration** (`offset-calib-request.json` → `report-offset-calib.json`):
   the 4-point ideal-device vindiff sweep at plain `tt`/27 °C through
   `corners.params`, pick-off read by an interpolated `FIND ... AT=5.75n`
   card. Zero-intercept least-squares gain **64.052698 V/V**
   (`offset-gain.json`; the committed records' 64.4571 V/V used the
   nearest-sample pick-off, which reads ~0.6 % high — the same rule
   difference the regen pilot decomposed).
2. **Nominal legs** (`offset-mc-{tt_mm,ss_mm}-request.json`): N=200, seed 1,
   sequential per-draw seeds, 27 °C — the committed N=200 campaigns' own
   convention — with the gain baked into the measurement card so the samples
   are input-referred mV directly. Resulting sigmas: `tt_mm` **2.2274 mV**,
   `ss_mm` **1.9193 mV** (the committed campaigns measured 2.3197 / 2.3782;
   different draw streams and the interpolated pick-off rule — each number
   is an estimate of the same σ with ~5 % relative SE, and both clear the
   row identically).
3. **Known-bad legs** (`offset-ctl-*.json`): same shape with
   `monte_carlo.mismatch_scale: 4` (sky130's `mc_mm_switch`), independently
   seeded (424242) — the `klt yield` negative-control convention. Observed
   control sigmas 9.11 / 7.48 mV ≈ 4× nominal, and both yield reports grade
   the control **`detected`** (Clopper-Pearson intervals disjoint from the
   nominal's at 95 % confidence).
4. **Determinism control** (`offset-det-tt_mm-request.json`): the repo's own
   negative-control convention — same seed sequence as the nominal `tt_mm`
   leg, per-instance mismatch off (`mismatch_scale: 0`). Across all 200
   draws: **stdev exactly 0.0**, mean −4.5e-12 mV.
5. **Yield** (`yield/`): `klt yield-samples` derives the sample set from the
   nominal + known-bad reports (paths repo-relative; the derivation block
   records both source hashes), the generator stamps the run provenance
   (seed 1, N 200, RNG identity, corner matrix `["tt_mm","ss_mm"]`), and
   `klt yield` grades against `yield/spec-limits.json`: the ratified
   "≤ 15 mV, 3σ" read as `target_sigma: 3` over the ±15 mV window, **no
   `target_yield`** (the row ratifies no yield fraction). Both reports:
   measurement `pass` (`sigma_to_spec` lower bound 5.91 / 6.89 ≥ 3),
   `sample_size.verdict: "sufficient"` (N=200 ≥ the 183 a ±0.01 interval
   needs at zero failures), negative control `detected`.

The `klt` producer pin for the yield steps is recorded in the generator
(`klayout-tools[yield]==0.9.2` via uvx); the grading side is the repo's
signoff pin and reads schema-1 yield reports whatever wrote them.

### The extracted-DUT legs (issue #412)

The 1208 archived simulations cover four-point `tt` and `ff` calibrations and
the nominal, 4× and mismatch-off populations at both corners.
The `tt` slope with a free intercept is **32.367273 V/V**. At `tt_mm`, the
nominal mean is 0.4868 mV and s is **2.2882 mV**. The 4× control has s of
8.1834 mV and the mismatch-off control has mean 0.7255 mV and zero spread.
The yield report passes with a lower `sigma_to_spec` limit of 5.70.
[Nominal-process record](../records/20261214-061708-d59849e7.md)

The current extracted requests measure raw output mV (see Regeneration). The
rest of this section describes the archived campaign.

The archived `ff_mm` measurement cards divide the interpolated output
difference in mV at 5.75 ns by 32.367273, the `tt` gain. The yield step
multiplies each archived draw by 32.367273 / **35.096022**, the free-intercept
slope of the four-point interpolated `ff` sweep. At `ff_mm` the nominal mean
is 0.4885 mV and s is **2.2977 mV**. The 4× control has s of 8.1974 mV and the
mismatch-off control has mean 0.7236 mV and zero spread. The yield report
passes with a lower `sigma_to_spec` limit of 5.68.
[Fast-process record](../records/20261214-072500-ea548ea3.md)

`yield/report-extracted-ff_mm.json` and its samples keep the `tt` gain. They
are the conversion's input and are not cited.

## Provenance

The item-5 power report was re-run on 2026-12-26 for the klt 0.10.10 pin
(issue #594; receipt `out-power-klt-0.10.10/batch-receipt.json`), and the
seven extracted `run.py power` records it is held to were minted the same
day by `power-batch.sh` on the repo-script route. The report supersedes
`report-power.json` for the active power citation. The following records
measure DUT SHA-256
`187f848aafdd42b4e8a16a1bb1ad21fbd9aef9c6e79d6dcf6d2e265e5b0acb74`
and supersede the earlier records for current characterization. Both sets
of records are preserved in the [append-only archive](../records/).

| Point | Previous record ID | Current record ID |
| --- | --- | --- |
| tt/27 °C, 1.98 V | `20261214-071745-df5881a` | `20261226-051454-9ed3d26` |
| ss/−40 °C, 1.98 V | `20261214-071749-df5881a` | `20261226-051458-9ed3d26` |
| ff/125 °C, 1.98 V | `20261214-071753-df5881a` | `20261226-051502-9ed3d26` |
| sf/−40 °C, 1.98 V | `20261214-071757-df5881a` | `20261226-051506-9ed3d26` |
| sf/125 °C, 1.98 V | `20261214-071801-df5881a` | `20261226-051510-9ed3d26` |
| fs/−40 °C, 1.98 V | `20261214-071804-df5881a` | `20261226-051514-9ed3d26` |
| fs/125 °C, 1.98 V | `20261214-071808-df5881a` | `20261226-051518-9ed3d26` |
| tt/27 °C, 1.8 V | `20261214-071836-df5881a` | `20261226-051547-9ed3d26` |
| tt/27 °C, 1.62 V | `20261214-071840-df5881a` | `20261226-051550-9ed3d26` |

The extracted item-6 reports still measure the klt 0.8.0 extraction. Their
batch netlist hash is `f5746891c1175dad03232289597e10f362199f57d963839321d9bbc9cc59e2f1`.
The active measurement body hashes to
`234da0190cf4b29acd25e9471817743c25520e2afbfd943cc562a5fe801e7e33`.
The previous reports and derived samples remain in the archive. Before
restoring their citations, rerun the two calibrations, two nominal Monte
Carlo legs, two 4× controls and two mismatch-off controls on the shared
fleet and regenerate both samples and yields. The envelope and signoff
gates require valid yields from both `tt_mm` and `ff_mm` to credit this
row. Each yield must trace to the current body and its corner's calibration,
nominal, 4× and mismatch-off runs. Its grading limits must match
`yield/spec-limits-extracted.json` (±15 mV, 3σ).

The extracted-DUT legs ran on 2026-12-14 with klt 0.10.0 on client and runner
(`runner_compatibility: match`); the power report on 2026-12-16 with klt
0.10.0 on the runner and a 0.10.6 development build on the client (also
`match`). All other fleet runs: runner/client klt 0.9.x (`runner_version_check: "warn"`),
versions recorded per report), ngspice-47 on the fleet `sim` image, sky130A
@ `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` (the repo pin; each report's
`worker_environment.pdk` records the stamp comparison). Batch receipts under
`out-*/batch-receipt.json`: every `out-*/` directory (item-5, calibration
and Monte Carlo legs alike) commit `batch-receipt.json` only — no per-unit
decks are kept. Decks regenerate deterministically from the committed
request + body of each leg.

## Regeneration

```sh
python3 scripts/t1-items56-envelope.py --write        # bodies + requests + yield inputs
python3 scripts/t1-items56-envelope.py --check        # drift gate (CI runs this too)
python3 scripts/t1-items56-envelope.py --selftest
```

Fleet runs (from this directory, one at a time):

```sh
klt sim regen-request.json          -o out-regen          --format json > report-regen.json
klt sim kickback-request.json       -o out-kickback       --format json > report-kickback.json
klt sim noise-request.json          -o out-noise          --format json > report-noise.json
klt sim power-request.json          -o out-power-klt-0.10.10 --format json > report-power-klt-0.10.10.json
klt sim offset-calib-request.json   -o out-calib          --format json > report-offset-calib.json
# then: --write --calib-report report-offset-calib.json (bakes the fitted gain)
klt sim offset-mc-tt_mm-request.json    -o out-offset-mc-tt_mm    --format json > report-offset-mc-tt_mm.json
# ... likewise mc-ss_mm, ctl-tt_mm, ctl-ss_mm, det-tt_mm
python3 ../../../scripts/t1-items56-envelope.py --yield-step tt_mm
python3 ../../../scripts/t1-items56-envelope.py --yield-step ss_mm
# then, from the repo root:
uvx --from "klayout-tools[yield]==0.9.2" klt yield \
    sim/comparator-decision/klt-t1/yield/samples-tt_mm.json \
    --limits sim/comparator-decision/klt-t1/yield/spec-limits.json \
    --format json > sim/comparator-decision/klt-t1/yield/report-tt_mm.json
# ... likewise ss_mm
```

For an extracted-offset replacement, write the eight fleet reports into a new
subdirectory of `klt-t1/`, keeping the `report-offset-extracted-*.json` names
within it. The extracted Monte Carlo requests measure raw output mV
(`pkdiff_mv`) and carry no gain, so all eight can be submitted together. The
yield step refers each corner's draws to the input with the gain fitted from
that corner's calibration, and `--check` refits it. The archived reports
predate this form (`vos_ir_mv`, divisor in the card) and measured an older
body. From the repository root, derive the two yields once all eight reports
are present.

```sh
t1=sim/comparator-decision/klt-t1
campaign=offset-klt-0.10.10
for corner in tt_mm ff_mm; do
    python3 scripts/t1-items56-envelope.py --yield-step "$corner" --extracted --campaign-dir "$campaign"
    leg="extracted-$corner"
    if [ "$corner" = ff_mm ]; then leg="$leg-calibrated"; fi
    uvx --from "klayout-tools[yield]==0.9.2" klt yield "$t1/$campaign/yield/samples-$leg.json" \
        --limits "$t1/yield/spec-limits-extracted.json" --format json > "$t1/$campaign/yield/report-$leg.json"
done
python3 scripts/t1-items56-envelope.py --pins --campaign-dir "$campaign"
```

Versioned samples record the paths and hashes of all four input reports.
Stage the reports and samples so klt can resolve their paths from Git. Use
the printed pins when citing the replacement yields in the manifest.

After any re-run, move the manifest citations (`--pins` prints the new
content hashes) and regenerate `manifests/t1-signoff-report.json` per
`manifests/README.md`.
