# DR-013: AC noise normalization, clocked injection reconciliation, and DR-006 disposition

- **Status**: proposed
- **Date**: 2026-12-03
- **Decided by**: *not yet decided* — proposed by issue #503's Builder pass;
  ratification or rejection is an operator decision. Nothing in this record
  changes any ratified bound or compliance status until its status becomes
  `ratified`.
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

   Re-running the extracted `fs`/125 °C closure case
   (`run.py noise-tran --dut extracted --corner fs --temp 125 --n 32 --seeds-per-point 4`,
   record [`20261204-000510-ba5e207b.md`](../../sim/comparator-decision/records/20261204-000510-ba5e207b.md),
   a provenance reissue of `20261203-211953-f93187d`, which superseded `20261122-123628-a22c816`):
   - **Statistic (a) — Pick-off MC (`N = 32`, gain `18.9031 V/V`)**:
     $\sigma = \mathbf{0.1230\text{ mV rms differential}}$, central 90%
     bootstrap interval **`[0.0983, 0.1427] mV`** (order statistics 50 and 950
     of 1,000), down from the historical un-divided `0.1951 mV`
     (`[0.1455, 0.2378] mV`).
   - **Statistic (b) — Decision-transition cross-check (`4` seeds/sign/point)**:
     $\sigma = \mathbf{0.0802\text{ mV}}$ from `k = 0.75` (`|Vod| = 0.0922 mV`,
     `+Vod 4/4`, `-Vod 1/4`, `0` unresolved); `k = 1.5` (`|Vod| = 0.1845 mV`,
     `+Vod 4/4`, `-Vod 0/4`) is degenerate (all-correct).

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
   verification. A fresh campaign is required to combine those changes.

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
- **Clocked noise of the modeled sources.** At the same corner the pick-off
  gives **0.1230 mV rms** over 32 seeds (central 90% bootstrap interval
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
     [Extracted closure deck](../../sim/comparator-decision/netlist-snapshots/20261204-000510-ba5e207b.spice#L240-L242).
  2. **Coarse decision-transition cross-check (statistic (b)).** At 4
     seeds/sign/point (`20261204-000510-ba5e207b`), only one of two overdrive
     pairs (`k = 0.75`) is non-degenerate (`4/4` vs `1/4` $\to$ `0.0802 mV`),
     so statistic (b) does not provide high-confidence independent
     corroboration of statistic (a).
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
     aperture. The 0.1230 mV result applies to the injected white sources.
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
2. **Adopt balanced `+0.5 / -0.5` differential AC drive with direct
   `inoise_total` (no extra $\sqrt{2}$) and per-side `diff / sqrt(2)`
   `TRNOISE` calibration as the standing measurement convention** for
   `run.py noise` and `run.py noise-tran`, with pick-off bootstrap intervals
   labeled explicitly as **central 90% bootstrap intervals (order statistics 50
   and 950 of 1,000)**. For the AC screen, refer each output-noise spectral
   component through the measured differential transfer at its frequency
   before integration. This preserves the historical 1 kHz–1 GHz comparison
   while correcting its drive and branch scaling. At `ff`/125 °C, dividing
   1.224311 mV of output noise by the 1 kHz gain of 8.377916 V/V instead
   gives 0.1461 mV. That DC-gain convention answers a different question
   once the preamp gain rolls off. The frequency-dependent integral is
   0.6009033 mV. [GF180 DC-gain convention](https://github.com/2AMLogic/gf180-comparator/blob/79b3eed6/sim/comparator-preamp-noise/records/20260910-125200-4805118.md).
3. **Update DR-006 Decision §4's AC stretch breach count from 4 of 7 to
   3 of 7** (the three 125 °C corners: `ff`/125 °C, `sf`/125 °C, `fs`/125 °C;
   `tt`/27 °C clears at `0.4640 mV`), graded before rounding against the
   balanced-drive records `20261203-220114-c90b25da` through
   `20261203-220120-c90b25da`. All seven points use 1.8 V. The ±10% supply
   endpoints remain ungraded. A “clears” entry compares the static preamp
   integral alone with the numerical limit. Both whole-comparator limits
   require decision-referred noise under the consumer's clock aperture.
4. **Recommend Option B for operator ratification.** Reopen the ≤1.0 mV
   whole-comparator compliance basis. Measure the decision-input-referred
   contributions of the reset PMOS pair, regenerative PMOS pair and clock
   shaper at all seven graded PVT points, or establish a conservative bound
   covering each point. Combine the modeled and omitted contributions with a
   common decision aperture and input reference, weighting each device spectrum
   and accounting for covariance. The 0.748 mV budget applies only if the
   decision-referred preamp RMS is 0.6636 mV under that aperture and is
   uncorrelated with the remaining contribution. At extracted `fs`/125 °C,
   repeat the decision-transition cross-check at informative overdrives with
   at least 64 independent trials per sign per point and report its uncertainty
   alongside the pick-off estimate.
   [Verification follow-up #508](https://github.com/2AMLogic/sky130-comparator/issues/508) ·
   [Device-noise bounds #510](https://github.com/2AMLogic/sky130-comparator/issues/510) ·
   [Decision cross-check #511](https://github.com/2AMLogic/sky130-comparator/issues/511).

   Option A would retain the historical closure only for the preamp, steering
   pair and tail equivalent-source model. It leaves whole-comparator noise
   unbounded. Under either option the three hot-corner AC failures stand.
   The SAR consumer allocates 1.0148 mV baseline and 0.5859 mV stretch.
   Applying the Option B bounds to that budget requires confirming the
   consumer's bandwidth and decision aperture. [Consumer noise row](../consumers.md).

   The market reviewers checked TI TLV3603 jitter, TLV3801 hysteresis and
   TLV3501 offset and hysteresis. Those quantities do not establish differential
   RMS decision noise at 125 °C under a comparable aperture. A competitive
   comparison also needs bandwidth, temperature and clock aperture.
   Bindra et al. measured 0.40 mV RMS on a 65 nm clocked comparator by
   fitting a decision CDF. The target and stretch limits are 2.5× and 1.5×
   that result. The paper supplies a circuit-class comparison and leaves
   competitiveness at the three SKY130 hot corners unresolved.
   [Bindra et al., Fig. 7](https://ris.utwente.nl/ws/portalfiles/portal/97766430/JSSCFINALVERSION_Harijot.pdf).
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
  `20261204-000510-ba5e207b`).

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
  normalization noted in PR #288 EE review finding F5; that finding belongs on
  the `sky130-sar-adc` tracker rather than being edited here.
- **Remaining historical clocked records.** The three schematic `noise-tran`
  records (`20261121-091933/094511/100659-4d73da9`) and six non-`fs`/125 °C
  extracted `noise-tran` records (`20261122-123625..123631-a22c816` excluding
  `123628`) remain historical pre-reconciliation measurements (injected at
  $\sqrt{2}\times$ differential RMS, with 50th/950th bootstrap order statistics
  printed as "95% CI") until re-run under schema 4.
