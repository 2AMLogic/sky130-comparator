# DR-013: AC noise normalization, clocked injection reconciliation, and DR-006 disposition

- **Status**: proposed
- **Date**: 2026-12-03
- **Decided by**: *not yet decided* — proposed by issue #503's Builder pass;
  ratification or rejection is an operator decision. Nothing in this record
  changes any ratified bound or compliance status until its status becomes
  `ratified`.
- **Operator ruling (2026-12-25)**: Option B, following
  [#509](https://github.com/2AMLogic/sky130-comparator/issues/509): reopen the
  whole-comparator target basis and carry the AC stretch failure
  ([ruling on PR #507](https://github.com/2AMLogic/sky130-comparator/pull/507)).
  Status stays `proposed` while the Judge and both ratification keys review.
- **AC noise convention**: ngspice `inoise_total` (output noise referred to the
  balanced differential input through the gain at each frequency), integrated
  1 kHz–1 GHz on the loop-broken preamp without the decision-stage gate load.
  It is not GF180's reset-loaded output-noise/passband-gain convention.
- **Relates to**: [DR-002](DR-002-target-spec-ratification.md) §2,
  [DR-006](DR-006-post-layout-noise-headroom-reopened.md) (Decision §4 and
  Amendment 1), issue #503.

## Context

The EE review of PR #288 and issue #503 identified three methodological defects
in the noise evidence supporting [DR-006](DR-006-post-layout-noise-headroom-reopened.md)
and its Amendment 1:

1. **AC loop-broken noise (`run.py noise`) applied an extra $\sqrt{2}$ factor
   on top of an already differential `inoise_total`.**
   The archived AC bench (`sim/comparator-decision/noise.py`) applied `AC 1`
   to `Vinp` alone (`Vinn` DC at `VCM = 0.9 V`) and probed
   `noise v(outp1,outn1) Vinp` over `1 kHz–1 GHz`. Because ngspice's
   `onoise_total` at `v(outp1,outn1)` already sums every noisy device across
   both preamp branches (and all extracted parasitics), and a 1 V AC source on
   `Vinp` alone already applies $v_{\text{id}} = v(\text{VINP}) - v(\text{VINN}) = 1\text{ V}$
   differential (plus $+0.5\text{ V}$ AC common mode), `inoise_total` is
   already the differential input-referred RMS noise voltage. Multiplying
   `inoise_total` by $\sqrt{2}$ double-counted branch noise by $2\times$ in
   variance ($+41.4\%$ in RMS).

   Reproducible balanced-drive replays (`Vdiff` AC 1 driving `+0.5` on `VINP`
   and `-0.5` on `VINN` around `VCM = 0.9 V` via ideal noiseless VCVSes
   `Evinp`/`Evinn`; `noise v(outp1,outn1) Vdiff` over `1 kHz–1 GHz`) verify
   this directly on ngspice-47 / sky130A `f6eeac7`:
   - **Symmetric schematic preamp (`tt`/27 °C)**: `inoise_total` is identical
     to 7 significant digits between `Vinp`-only (`0.4033674 mV`, archived log
     `sim/comparator-decision/corners/20261121-033551-4d73da9/noise.log`) and
     balanced drive (`0.4033674 mV`, replay record
     `sim/comparator-decision/records/20261203-220113-c90b25da.md`), with
     identical `onoise_total = 1.202271 mV`. At 1 kHz both drives give
     9.693432 V/V from the 1 V reference to the differential preamp output.
   - **Extracted post-layout preamp**. At `ff`/125 °C the 1 kHz gains are
     8.383752 V/V (`Vinp`-only) and 8.377916 V/V (balanced). The former
     exceeds the latter by **0.06966%**. Over **1 kHz–1 GHz**, balanced drive
     raises integrated input RMS from 0.6000216 to 0.6009033 mV (**0.14694%**).
     Input-referred noise uses the gain at each frequency. Across the seven
     extracted corners the integrated RMS changes by +0.137–0.179%, while
     output RMS is identical to seven significant digits under both drives.

   Reproduce these measurements from the repository root on sky130A
   `f6eeac7` and ngspice-47. The deck measures `mag(v(outp1)-v(outn1))`
   with `ac lin 1 1000 1000` and prints the band-integrated noise totals
   separately. Each input stimulus has 1 V differential amplitude.

   ```sh
   for drive in balanced vinp-only; do
     python3 sim/comparator-decision/run.py noise --dut schematic --corner tt --temp 27 --drive "$drive"
     python3 sim/comparator-decision/run.py noise --dut extracted --corner ff --temp 125 --drive "$drive"
   done
   ```

   Gain comparison at 1.8 V and 0.9 V common mode, rerun with ngspice-47,
   sky130A `f6eeac7` and the harness at `ba5e207b` (comparison `20261204-000259-ba5e207b`).
   These local gain-probe runs are diagnostic. The seven-corner grades below use the
   balanced-drive records.

   | DUT and PVT | Drive | Gain at 1 kHz (V/V) | Integrated input RMS (mV) | Integrated output RMS (mV) | Gain-probe deck and raw output |
   |---|---|---:|---:|---:|---|
   | Schematic tt/27 °C | balanced | 9.693432 | 0.4033674 | 1.202271 | [Deck](../../sim/comparator-decision/corners/gain-comparison-20261204-000259-ba5e207b/schematic-tt-27-balanced.spice) · [log](../../sim/comparator-decision/corners/gain-comparison-20261204-000259-ba5e207b/schematic-tt-27-balanced.log) |
   | Schematic tt/27 °C | Vinp-only | 9.693432 | 0.4033674 | 1.202271 | [Deck](../../sim/comparator-decision/corners/gain-comparison-20261204-000259-ba5e207b/schematic-tt-27-vinp-only.spice) · [log](../../sim/comparator-decision/corners/gain-comparison-20261204-000259-ba5e207b/schematic-tt-27-vinp-only.log) |
   | Extracted ff/125 °C | balanced | 8.377916 | 0.6009033 | 1.224311 | [Deck](../../sim/comparator-decision/corners/gain-comparison-20261204-000259-ba5e207b/extracted-ff-125-balanced.spice) · [log](../../sim/comparator-decision/corners/gain-comparison-20261204-000259-ba5e207b/extracted-ff-125-balanced.log) |
   | Extracted ff/125 °C | Vinp-only | 8.383752 | 0.6000216 | 1.224311 | [Deck](../../sim/comparator-decision/corners/gain-comparison-20261204-000259-ba5e207b/extracted-ff-125-vinp-only.spice) · [log](../../sim/comparator-decision/corners/gain-comparison-20261204-000259-ba5e207b/extracted-ff-125-vinp-only.log) |

   | Corner (extracted unless noted) | Historical $\sqrt{2}\times$ record (mV) | Archived `Vinp`-only raw log (mV) | Balanced-drive replay (mV) | Balanced vs. `Vinp`-only | vs. $\le 0.6$ mV stretch (pre-rounding) | Terminal AC reissue (historical record in chain) |
   |---|---|---|---|---|---|---|
   | `tt`/27 °C (schematic) | 0.5704 | 0.4033674 | 0.4033674 | 0.000% | clears | `20261203-220113-c90b25da` (`20261121-033551-4d73da9`) |
   | `sf`/−40 °C | 0.4877 | 0.3448680 | 0.3454311 | +0.163% | clears | `20261203-220118-c90b25da` (`20261122-123607-a22c816`) |
   | `ss`/−40 °C | 0.5409 | 0.3824870 | 0.3831288 | +0.168% | clears | `20261203-220115-c90b25da` (`20261122-123605-a22c816`) |
   | `fs`/−40 °C | 0.5426 | 0.3837098 | 0.3843984 | +0.179% | clears | `20261203-220119-c90b25da` (`20261122-123609-a22c816`) |
   | `tt`/27 °C | 0.6553 | 0.4633452 | 0.4640473 | +0.152% | **clears** (was breached) | `20261203-220114-c90b25da` (`20261122-123557-a22c816`) |
   | `ff`/125 °C | 0.8486 | 0.6000216 | **0.6009033** | +0.147% | **breached** (both unscaled & balanced) | `20261203-220116-c90b25da` (`20261122-123606-a22c816`) |
   | `sf`/125 °C | 0.8555 | 0.6049002 | **0.6057585** | +0.142% | **breached** | `20261203-220117-c90b25da` (`20261122-123608-a22c816`) |
   | `fs`/125 °C | 0.9372 | 0.6626940 | **0.6636048** | +0.137% | **breached** (1.51$\times$ under 1.0 mV target) | `20261203-220120-c90b25da` (`20261122-123610-a22c816`) |

   All seven extracted raw archived logs live in
   `sim/comparator-decision/corners/20261122-08*-0e27f80/noise.log`; all eight
   balanced-drive replays carry archived decks (`netlist-snapshots/`) and raw
   logs (`corners/`) on sky130A `f6eeac7` / ngspice-47.

   **Provenance correction.** Each balanced AC measurement is one
   deterministic small-signal device-noise integration. The
   `model-card-monte-carlo` label on the December replays was incorrect.
   The eight provenance-only reissues (`20261203-220113-c90b25da` through
   `20261203-220120-c90b25da`) carry the original decks, logs, PVT and
   simulation environment. The table cites these terminal records. Each links to its
   original replay through `Supersedes`. The terminal records grade the integral
   as a **preamp-only static AC figure**; the superseded replays' "lower bound"
   wording is withdrawn (EE review F1). The decision aperture weights the same
   sources differently, so the integral neither bounds nor floors clocked
   decision noise. The measured integrals are unchanged.

2. **Clocked transient noise (`run.py noise-tran`) injected $\sqrt{2}\times$ too
   much differential RMS on both the preamp inputs and the steering gates.**
   Both AC anchors — preamp `noise` and the steering+tail latch front-end
   sub-model (`_latch_noise_deck`, verified identically under balanced drive:
   `0.2688604 mV` schematic `tt`/27 °C; `0.3943827 mV` balanced vs
   `0.3933350 mV` `Vstp`-only at extracted `fs`/125 °C) — already yield total
   **differential** input/gate-referred RMS. Because `noise-tran` injects two
   equal, independent `TRNOISE` sources per pair (`Vinp`/`Vinn` and
   `Vstp`/`Vstn`), $\text{Var}(n_p - n_n) = \text{Var}(n_p) + \text{Var}(n_n) = 2\sigma_{\text{side}}^2$,
   so matching a differential target $\sigma_{\text{diff}}$ requires
   $\sigma_{\text{side}} = \sigma_{\text{diff}} / \sqrt{2}$ per side.
   Historically, `noise_tran.py` injected $\sigma_{\text{diff}}$ on *each* side
   of both pairs, producing $\sqrt{2}\,\sigma_{\text{diff}}$ differential RMS
   ($2\times$ noise variance).

   The archived calibration sampled adaptive solver points. It reported the
   following values with per-side targets derived as $\sigma_{\text{diff}}/\sqrt{2}$ using
   two-source ngspice-47 pair calibration decks
   (`injcal_input.log` / `injcal_gate.log` under
   `sim/comparator-decision/corners/20261204-000510-ba5e207b/`):
   - **Preamp input pair**: balanced AC diff target `0.6636 mV` $\to$
     per-side target `0.4692 mV` $\to$ achieved per-side `0.4665 mV`
     (`corr = 0.0030`), achieved differential RMS **`0.6588 mV`**.
   - **Steering gate bias (EE review F2)**: the archived latch bench biased both
     gates at `v(OUTP1)` = 1.296623 V, one side's DC. The symmetric proxy now
     uses the mean of the two preamp outputs, 1.298619 V (`noise_tran.py`,
     stage 2). The archived 32-seed run used 1.296623 V. Its bootstrap
     interval describes seed variation at that bias. A change in the static
     gate-noise anchor alone cannot bound the change in clocked pick-off σ.
   - **Steering gate pair**: balanced AC diff target `0.3944 mV` $\to$
     per-side target `0.2789 mV` $\to$ achieved per-side `0.2791 mV`
     (`corr = 0.0003`), achieved differential RMS **`0.3947 mV`**.

   The superseded clocked estimate at extracted `fs`/125 °C used
   `run.py noise-tran --dut extracted --corner fs --temp 125 --n 32 --seeds-per-point 4`. The archived
   record [`20261204-000510-ba5e207b.md`](../../sim/comparator-decision/records/20261204-000510-ba5e207b.md)
   is a provenance reissue of `20261203-211953-f93187d`, which superseded `20261122-123628-a22c816`.
   - **Statistic (a) — Pick-off MC (`N = 32`, gain `18.9031 V/V`)**:
     $\sigma = \mathbf{0.1230\text{ mV rms differential}}$, central 90%
     bootstrap interval **`[0.0983, 0.1427] mV`** (order statistics 50 and 950
     of 1,000), down from the historical un-divided `0.1951 mV`
     (`[0.1455, 0.2378] mV`).
   - **Statistic (b) — Decision-transition cross-check (`4` seeds/sign/point)**:
     $\sigma = \mathbf{0.0802\text{ mV}}$ from `k = 0.75` (`|Vod| = 0.0922 mV`,
     `+Vod 4/4`, `-Vod 1/4`, `0` unresolved); `k = 1.5` (`|Vod| = 0.1845 mV`,
     `+Vod 4/4`, `-Vod 0/4`) is degenerate (all-correct).

   These two estimates describe the archived setup. A uniform-time replay of
   its recorded input and gate amplitudes (544.335 and 323.5 µV) measured
   **0.6300 and 0.3744 mV** differential against targets of 0.6636 and
   0.3944 mV. The adaptive-grid calibration under-injected both by about 5%.
   With a free decision midpoint the four-trial counts admit arbitrarily
   small widths at the one mixed level. The 0.0802 mV estimate assumed zero offset. The terminal record
   withdraws the bound comparison pending new draws. [Append-only correction](../../sim/comparator-decision/records/20261204-073421-1cec3007.md).

   For a linear response, dividing both injection amplitudes by √2 would
   take 0.1951 mV to about 0.1380 mV. The archive gives 0.1230 mV.
   Its seed intervals are unknown, so the difference cannot be attributed
   to retries. A second uncertainty is the 18.9031 V/V referral, fitted
   through the origin using positive overdrives up to 10 mV. The extracted
   device has a nonzero pick-off at zero overdrive.

   The current bench fits the noise-free slope at ±0.1 and ±0.2 mV with a
   free intercept. At extracted `fs`/125 °C the two centered differences
   give 17.0535 and 17.0594 V/V. Using their fitted slope (17.0582 V/V)
   to re-refer the archived output spread gives about **0.1363 mV**
   (central 90% interval **0.1089–0.1581 mV**). This rescales the same
   32 draws by 18.9031/17.0582. It supplies no new trials and carries the
   original bias, source amplitudes and unknown retry intervals. New
   campaigns also measure RMS and correlation on a uniform time grid
   (32 samples per source update) for both amplitude calibration and pair
   verification. The four signed readings below reproduce the centered gain
   with the gain decks at `b8fd03ac`, extracted fs/125 °C, 1.8 V, sky130A
   `f6eeac7`, ngspice-47. The output is measured 0.65 ns after the evaluate
   edge. These are noise-free diagnostic readings
   (decks and logs: [+0.2 mV](../../sim/comparator-decision/corners/dr013-gain-20261225-152558-4d220ae4/),
   [the other three](../../sim/comparator-decision/corners/dr013-gain-20261225-165020-2c8f9ae0/);
   [record](../../sim/comparator-decision/records/20261225-170500-2c8f9ae0.md)).

   | Signed input (mV) | Differential output pick-off (mV) |
   |---:|---:|
   | −0.2 | 11.18780 |
   | −0.1 | 12.89584 |
   | +0.1 | 16.30653 |
   | +0.2 | 18.01154 |

   A calibration-only run at the mean steering bias (1.2986185 V), [archived
   here](../../sim/comparator-decision/corners/dr013-calibration-20261225-151500-160769db/), measured
   0.817696 V/V RMS per unit source amplitude. Its uniform-grid differential
   checks gave 0.663478 mV (input target 0.663605) and 0.393289 mV (gate
   target 0.394171). An earlier unarchived run at `b8fd03ac` reported
   0.817302, 0.657851 and 0.393808; this record replaces those values.
   This run stopped before the Monte Carlo trials. The
   clocked spread under the current calibration awaits a fleet replay.

   Independent sides also inject common-mode RMS of half the differential
   target, about 0.332 mV at the input. The differential AC measurement
   supplies no common-mode calibration. A matched-waveform diagnostic at
   zero overdrive drove the extracted DUT with one captured input and gate
   trace. Projecting both pairs onto equal and opposite disturbances kept
   their instantaneous differences intact. The differential output pick-off
   moved from 12.46570 to 12.46778 mV. This single draw tests sensitivity
   to common mode ([decks and logs](../../sim/comparator-decision/corners/dr013-control-20261225-165020-2c8f9ae0/); [record](../../sim/comparator-decision/records/20261225-170500-2c8f9ae0.md)). Estimating the effect on spread requires an ensemble
   comparison. The runner's `--differential-only` option provides the control.
   [Replay](../../sim/comparator-decision/pilots/replay-noise-control.py) ·
   [Archived waveform](../../sim/comparator-decision/pilots/fs125-noise-control-20261204.csv).

   To reproduce just the calibration on the supported sim image, start with
   a new scratch directory. This first chunk exits 3 after the four
   noise-free gain decks. It writes the signed pick-offs under `decks/`
   and the AC anchors, achieved RMS and pair logs to `preamble.json`.

   ```sh
   python3 sim/comparator-decision/run.py noise-tran --dut extracted --corner fs --temp 125 \
     --n 32 --seeds-per-point 4 --resume-dir fs125-calibration --chunk-decks 4
   ```

3. **Pick-off bootstrap interval label and omitted PMOS noise sources.**
   `noise_tran.py` takes sorted bootstrap values `boot[49]` and `boot[949]`
   (1-based order statistics 50 and 950 of 1,000 resamples — the 5th and 95th
   percentiles), which is a **central 90% bootstrap interval**, not the
   `95% CI` label printed by historical records and DR-006 Amendment 1.
   Separately, `noise-tran` models noise from the **preamp** (`XM_PTAIL`,
   `XM_PINP`/`XM_PINN`, `XR_LP`/`XR_LN`, `XM_C1P`/`XM_C1N`, plus extracted
   preamp parasitics) and the **latch steering pair and tail**
   (`XM_STN_P`/`XM_STN_N`, `XM_TAIL2`, plus extracted latch front-end
   parasitics), propagated through the full clocked evaluate trajectory, while
   **omitting** device noise from the **cross-coupled regenerative PMOS pair**
   (`XM_LATP_P`/`XM_LATP_N`), the **reset PMOS pair** (`XM_RST_P`/`XM_RST_N`),
   and the **clock shaper** (`XR_CLKS`/`XM_CLKCAP`).

## Separate Assessment of DR-006's Two Dispositions

### 1. Target bound ($\le 1.0$ mV rms differential) — DR-006 Amendment 1 closure

- **AC preamp noise.** At `fs`/125 °C the 1 kHz–1 GHz integral is
  **0.6636 mV rms**, the highest of the seven extracted corners. If the preamp
  contributed 0.6636 mV rms at the decision input under the same clock aperture
  as the other sources, and its contribution were uncorrelated with their
  aggregate, the 1.0 mV target would leave a **conditional budget of
  0.748 mV rms** for that aggregate (`sqrt(1.0² − 0.6636²)`).
  The AC bench measures the band integral without a clock aperture.
  [Balanced-drive AC record](../../sim/comparator-decision/records/20261203-220120-c90b25da.md).
- **Superseded clocked measurement.** At the same corner the archived pick-off
  gave **0.1230 mV rms** over 32 seeds (central 90% bootstrap interval
  **[0.0983, 0.1427] mV**). This bench uses the AC preamp integral to set its
  white input injection and also injects steering-pair and tail noise. Adding
  either the estimate or its interval endpoint to the AC result in quadrature
  would count the preamp twice under different spectral weightings. These
  measurements therefore supply no combined decision-noise margin.
  [Clocked record](../../sim/comparator-decision/records/20261204-000510-ba5e207b.md).

The following evidence is needed for whole-comparator closure.

  1. **Omitted device noise.** The reset PMOS pair samples noise on
     `OUTP`/`OUTN` at reset release. The cross-coupled PMOS pair contributes
     during regeneration. Noise from the clock shaper (`XR_CLKS`/`XM_CLKCAP`)
     reaches the reset and tail gates through `CLKT`. The extracted deck also
     couples `CLKT` unequally to `OUTN` (2.7415e−17 F) and `OUTP`
     (4.2763e−17 F), so differential cancellation needs verification.
     The full extraction also contains 23 resistor branches outside the two AC
     partitions. For example, the 282.687 Ω regenerative drain leg
     `R_OUTP__t0_OUTP` contributes thermal noise with open-circuit density
     squared 4kTR. Option B requires a decision-referred bound for these
     resistors through the same aperture, with covariance where applicable.
     [Extracted closure deck](../../sim/comparator-decision/netlist-snapshots/20261204-000510-ba5e207b.spice#L240-L242).
  2. **Coarse decision-transition cross-check (statistic (b)).** At extracted
     `fs`/125 °C the one mixed decision level leaves a free-midpoint width
     unmeasurable. The 0.0802 mV zero-midpoint estimate has been withdrawn
     as corroboration. The original four trials per sign and overdrive are
     preserved in the correction. [Higher-count cross-check](https://github.com/2AMLogic/sky130-comparator/issues/511).
  3. **Sample size and interval coverage.** `N = 32` pick-off seeds provides a
     central 90% bootstrap interval (`[0.0983, 0.1427] mV`), not a 95% CI, and
     only `fs`/125 °C has been re-run under the reconciled `diff/sqrt(2)`
     amplitudes; the other six extracted corners and three schematic corners
     remain on historical (un-divided per-side injection) records.
  4. **White-band PSD approximation.** `TRNOISE` uses a white Gaussian update
     grid (source interval `ts = 0.37 ns`; a solver-failed deck is retried at
     0.41 ns, which changes that seed's injected spectrum) matched to the `1 kHz–1 GHz` integrated RMS rather
     than shaped $1/f$ + thermal device PSDs. Equal integrated input RMS can
     produce different decision variance under a clock-dependent sampling
     aperture. Here 1 GHz is the upper edge of the historical preamp screen.
     It also sets the amplitude assigned to the white transient sources. A
     density-matched source would scale amplitude with its update interval
     to hold low-frequency power density fixed. Closure requires measuring
     aperture-weighted spectra and sensitivity to the update interval.
     For a white plateau, define effective bandwidth as integrated power
     divided by plateau power density. When totals match, the ratio of
     injected to device plateau power density is the device effective
     bandwidth divided by the injected effective bandwidth. Spreading
     the same power more widely understates the plateau density in a
     narrower decision band. This is the regime documented for the
     [SG13G2 latch](https://github.com/2AMLogic/sg13g2-comparator/blob/a6be1c2a/sim/comparator-transient-noise/records/20260921-154729-41cbc7f.md).
     For this block the signed error in decision variance depends on the
     integral of the spectral difference weighted by the squared aperture
     response. Neither that weighting nor a numerical bound has been measured.
     **Retry provenance (EE review F3).** The archived record cites 0.37 ns
     and does not say whether any of its 32 pick-off seeds, or its decision
     seeds, were retried at 0.41 ns: the harness did not log retries, so the
     interval behind each cited seed cannot be established from the archive.
     `noise_tran.py` now records every retried deck in the record's
     per-seed interval provenance. Until a rerun states that no seed was
     retried, or reports the affected seeds and their effect, the `0.1230 mV`
     and `0.0802 mV` figures are cited as 0.37 ns nominal. That rerun is a
     batch job tracked with #508.

### 2. Stretch bound ($\le 0.6$ mV rms differential) — DR-006 Decision §4

- The historical **4-of-7** AC stretch breach count (`tt`/27 °C, `ff`/125 °C,
  `sf`/125 °C, `fs`/125 °C) was an artifact of the extra $\sqrt{2}$ multiplier
  pulling `tt`/27 °C (`0.4640 mV`) above `0.6 mV`.
- Graded before rounding on the verified balanced-drive AC convention (and
  equivalently on the unscaled archived `Vinp`-only logs), the loop-broken preamp's
  1 kHz–1 GHz AC integral exceeds `≤ 0.6 mV` at **three of seven** corners — specifically
  all three **125 °C hot corners**: `ff`/125 °C (`0.6009033 mV`), `sf`/125 °C
  (`0.6057585 mV`), and `fs`/125 °C (`0.6636048 mV`) — and clears at the four
  remaining corners (`sf`/−40 °C `0.345431 mV`, `ss`/−40 °C `0.383129 mV`,
  `fs`/−40 °C `0.384398 mV`, and `tt`/27 °C `0.464047 mV`).
- **Clocked decision-noise stretch compliance remains open.** The AC
  integral uses the static preamp transfer. Bounding whole-comparator
  decision noise requires source spectra weighted through the clocked
  aperture across all seven graded corners. The three AC breaches stand.

## Decision (proposed)

1. **Keep the ratified bounds unchanged**: target $\le 1.0$ mV rms differential
   and stretch $\le 0.6$ mV rms differential (DR-002 §2). Nothing is relaxed.
2. **Adopt balanced differential excitation and remove the extra √2.** Keep
   the 1 kHz–1 GHz integral as the fixed-band historical screen. Its upper
   edge has no established relationship to the decision aperture. At
   extracted `ff`/125 °C, the balanced gain-probe deck above with only the
   upper frequency of its `noise` command varied gives the following
   diagnostics (ngspice-47, sky130A `f6eeac7`, 20 points/decade).

   | Upper edge | Integrated input RMS (mV) | Integrated output RMS (mV) |
   |---:|---:|---:|
   | 250 MHz | 0.2734458 | 1.181033 |
   | 1 GHz | 0.6009033 | 1.224311 |
   | 4 GHz | 1.356747 | 1.263180 |
   | 16 GHz | 2.093402 | 1.352387 |

   Decks and raw logs: [`dr013-bandwidth-20261225-151407-160769db`](../../sim/comparator-decision/corners/dr013-bandwidth-20261225-151407-160769db/), which also holds the `fs`/125 °C deck behind the 6.851408 V/V gain below ([record](../../sim/comparator-decision/records/20261225-153200-4d220ae4.md)).

   Referring each frequency through the falling gain amplifies the
   high-frequency input integral. Referring integrated output noise through
   passband gain instead gives 0.1461 mV at `ff`/125 °C and 0.1556 mV at
   `fs`/125 °C (1.066359 mV / 6.851408 V/V) at the 1 GHz edge. The GF180
   bench includes the decision stage in reset, whose gate capacitance loads
   the preamp. A SKY130 comparison on that basis needs its corresponding load
   and a bandwidth-convergence check. Whole-comparator grading requires the
   clocked transfer at the consumer aperture. [GF180 measurement](https://github.com/2AMLogic/gf180-comparator/blob/79b3eed6/sim/comparator-preamp-noise/records/20260910-125200-4805118.md).

   For the white-source experiment, each independent side receives its own
   pair's differential target divided by √2. Report its source band, update
   intervals and central 90% pick-off bootstrap interval (order statistics
   50 and 950 of 1,000).
3. **Update DR-006 Decision §4's AC stretch breach count from 4 of 7 to
   3 of 7** (the three 125 °C corners: `ff`/125 °C, `sf`/125 °C, `fs`/125 °C;
   `tt`/27 °C clears at `0.4640 mV`), graded before rounding against the
   balanced-drive records `20261203-220114-c90b25da` through
   `20261203-220120-c90b25da`. All seven points use 1.8 V. The ±10% supply
   endpoints remain ungraded under the seven-point DR-006 comparison.
   GF180 characterized its reset-loaded preamp over five process corners, three
   temperatures and three supplies (45 points). The SKY130 count therefore
   gives no supply-endpoint verdict. [GF180 corner matrix](https://github.com/2AMLogic/gf180-comparator/blob/79b3eed6/sim/comparator-preamp-noise/records/20260910-125200-4805118.md).
   A “clears” entry compares the static preamp
   integral alone with the numerical limit. Both whole-comparator limits
   require decision-referred noise under the consumer's clock aperture.
4. SG13G2 ratified a clocked whole-latch measurement for the same noise limits.
   Its subsequent campaign included regenerative and reset sources and reported
   1.305 mV RMS, exceeding both limits. It retained its static AC result as a
   separately reportable lower bound. This precedent supports requiring
   decision-referred evidence for SKY130 Option B. [SG13G2 noise row](https://github.com/2AMLogic/sg13g2-comparator/blob/a6be1c2/README.md#L99).

   **Recommend Option B for operator ratification.** Reopen the ≤1.0 mV
   whole-comparator compliance basis. Measure the decision-input-referred
   contributions of the reset PMOS pair, regenerative PMOS pair and clock
   shaper, together with thermal noise from extracted resistors outside both
   AC partitions, at all seven graded PVT points, or establish a conservative bound
   covering each point. Combine the modeled and omitted contributions with a
   common decision aperture and input reference, weighting each device spectrum
   and accounting for covariance. The 0.748 mV budget applies only if the
   decision-referred preamp RMS is 0.6636 mV under that aperture and is
   uncorrelated with the remaining contribution. At extracted `fs`/125 °C,
   repeat the decision-transition cross-check at informative overdrives with
   at least 64 independent trials per sign per point. Fit threshold and width
   jointly, report signed unresolved counts and uncertainty, and compare
   with the pick-off estimate under the same injection model.
   [Verification follow-up #508](https://github.com/2AMLogic/sky130-comparator/issues/508) ·
   [Device-noise bounds #510](https://github.com/2AMLogic/sky130-comparator/issues/510) ·
   [Decision cross-check #511](https://github.com/2AMLogic/sky130-comparator/issues/511).

   Option A would retain the historical closure only for the preamp, steering
   pair and tail equivalent-source model. It leaves whole-comparator noise
   unbounded. Under either option the three hot-corner AC failures stand.
   The SAR consumer allocates 1.0148 mV baseline and 0.5859 mV stretch.
   Applying the Option B bounds to that budget requires confirming the
   consumer's bandwidth and decision aperture. The target leaves 14.8 µV of
   baseline allocation. A stretch compatibility claim needs ≤0.5859 mV on
   that basis, 14.1 µV tighter than the comparator stretch. [Consumer noise row](../consumers.md).

   The market reviewers checked TI TLV3603 jitter, TLV3801 hysteresis and
   TLV3501 offset and hysteresis. Those quantities do not establish differential
   RMS decision noise at 125 °C under a comparable aperture. A competitive
   comparison also needs bandwidth, temperature and clock aperture.
   Bindra et al. measured 0.40 mV RMS on a 65 nm clocked comparator by
   fitting a decision CDF. The target and stretch limits are 2.5× and 1.5×
   that result. The paper supplies a circuit-class comparison and leaves
   competitiveness at the three SKY130 hot corners unresolved.
   [Bindra et al., Fig. 7](https://ris.utwente.nl/ws/portalfiles/portal/97766430/JSSCFINALVERSION_Harijot.pdf).
   Miyahara et al. measured 0.6 mV at 1σ with 0.5 V input common mode.
   The market review cites a typical 5.9 nV/√Hz input noise density for
   the ADI comparators below. The HMC674 value remains unverified against
   the primary PDF in this review. Converting density to clocked RMS
   requires the noise spectrum and aperture. None of these sources supplies a
   like-for-like 125 °C result for the operator's ruling in #509. When
   [#508](https://github.com/2AMLogic/sky130-comparator/issues/508) and
   [#510](https://github.com/2AMLogic/sky130-comparator/issues/510) supply
   bounds, report temperature, supply, input bandwidth and SAR decision
   aperture alongside any public comparison. A target-grade pass alone
   cannot establish competitive hot-corner noise.
   [Miyahara et al., Fig. 9](https://www.ssc.pe.titech.ac.jp/private/publications/2008/ASSCC/miyahara.pdf) ·
   [HMC674LC3C](https://www.analog.com/media/en/technical-documentation/data-sheets/hmc674lc3c-674lp3e.pdf) ·
   [HMC874LC3C](https://www.analog.com/media/en/technical-documentation/data-sheets/hmc874lc3c.pdf).
   [Market comparison](https://github.com/2AMLogic/sky130-comparator/pull/507#issuecomment-7394978504) ·
   [Catalog comparison](https://github.com/2AMLogic/sky130-comparator/pull/507#issuecomment-7395004206) ·
   [Operator decision](https://github.com/2AMLogic/sky130-comparator/issues/509).

## Alternatives considered

- **Reissue AC records solely by removing $\sqrt{2}$ from the archived
  `Vinp`-only logs without balanced-drive replay.** Rejected as the primary
  basis: on the asymmetric extracted layout, `Vinp`-only drive mixes in
  $+0.5\,A_{\text{cm}\to\text{dm}}$, leaving `ff`/125 °C sitting at
  `0.6000216 mV` — just 21.6 nV over the stretch bound. Replaying all seven
  extracted corners and schematic `tt`/27 °C under balanced `+0.5 / -0.5`
  drive resolves the gain convention cleanly (`ff`/125 °C = `0.6009033 mV`),
  while the unscaled archived logs are tabulated alongside for full auditability.
- **Claim the `≤ 0.6 mV` stretch now clears based on the `0.1230 mV` clocked
  `noise-tran` measurement.** Rejected: `CLAUDE.md` forbids using a different
  method (especially one that omits reset, regenerative PMOS and clock-shaper noise
  and uses a white-band proxy) to erase the measured AC preamp breaches at three hot corners.
- **Re-run all six other extracted corners and three schematic corners of
  `noise-tran` in this issue.** Deferred: `fs`/125 °C is the binding closure
  corner named by DR-006 Decision §3 and issue #503; historical `noise-tran`
  records at the other corners are explicitly flagged wherever cited as
  pre-reconciliation ($\sqrt{2}\times$ over-injected) with
  central 90% bootstrap intervals.

## Spec lines affected

- The README and consumer noise rows identify the reconciled measurements
  and the historical DR-006 Amendment 1 ruling. Option B is proposed.
  Ratification of the compliance disposition remains with the operator.
- `sim/characterization-report.md` §2 links this proposed record and the new
  append-only evidence records (`20261203-220113-c90b25da`,
  `20261203-220114-c90b25da`–`20261203-220120-c90b25da`,
  `20261204-073421-1cec3007`, the withdrawal of the clocked comparison in `20261204-000510-ba5e207b`).

## Consequences

- **No ratified spec bound changes.** `DR-006` stays untouched (append-only);
  any ratification of Option A or Option B will be recorded by ratifying this
  DR (or an explicit follow-on amendment).
- **Use a fresh schema 4 resume directory.** Schema 2 introduced per-side
  scaling. Schema 3 added retry provenance. Schema 4 uses uniform-time
  calibration and the centered pick-off gain. The December closure record
  and its reissue predate retry logging.
- **Cross-pollination (`CLAUDE.md`).** The sibling `2AMLogic/sky130-sar-adc`
  comparator AC noise bench carries the same `Vinp`-only `AC 1` + `× sqrt(2)`
  normalization noted in PR #288 EE review finding F5; the embedded comparator has its own topology and requires its own
  balanced-drive comparison. [SAR ADC issue #1213](https://github.com/2AMLogic/sky130-sar-adc/issues/1213).
- **Report §2 at merge `2c8f9ae0`.** Merging `main` replaced its rewritten
  §2 noise text, which used the √2-scaled framing this record retires, with
  the balanced-drive text. This is intentional. Main's SG13G2 comparison
  paragraph is kept.
- **Remaining historical clocked records.** The three schematic `noise-tran`
  records (`20261121-091933/094511/100659-4d73da9`) and six non-`fs`/125 °C
  extracted `noise-tran` records (`20261122-123625..123631-a22c816` excluding
  `123628`) remain historical pre-reconciliation measurements (injected at
  $\sqrt{2}\times$ differential RMS, with 50th/950th bootstrap order statistics
  printed as "95% CI") until re-run under schema 4.
