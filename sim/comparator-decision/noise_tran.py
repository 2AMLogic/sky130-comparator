"""`noise-tran`: regeneration-inclusive input-referred noise.

Transient-noise Monte Carlo with equivalent-source injection (issue #41), plus
the chunked/resumable campaign driver that runs it inside a wall-clock budget
(issue #100). Both halves are in one module: the campaign exists only to drive
this experiment, and the two share its decks and constants.

One of the seven experiment modules `run.py` drives; see its docstring for the
experiment as a whole and `_shared.py` for the preamble they share. Moved here
verbatim from run.py by issue #224.
"""

from __future__ import annotations

import dataclasses
import math
import statistics
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

_EXPERIMENT_DIR = str(Path(__file__).resolve().parent)
if _EXPERIMENT_DIR not in sys.path:
    # Siblings of a path-loaded module under a hyphenated directory name: see
    # _shared.py's docstring for why this is how they reach each other.
    sys.path.insert(0, _EXPERIMENT_DIR)

import _shared  # noqa: E402  -- `_shared._run{,_many}` are patch seams
import noise  # noqa: E402  -- `noise.run_noise` is a patch seam
from _shared import (  # noqa: E402
    NOISE_FSTART_HZ,
    NOISE_FSTOP_HZ,
    PEX_LATCH_FRAGMENT,
    RESET_NS,
    RESET_TR_NS,
    STEERING_GATE_INJECTION,
    TERMINAL_GATE,
    VCM,
    VDD,
    _begin_dut_record,
    _clock_stimulus,
    _deck_preamble,
    _dut_device_line,
    _dut_fragment,
    _dut_lines,
    _finalize_record,
    _record_header,
    _retie_star_legs,
    dut_provenance,
    post_layout_delta_lines,
)
from noise import (  # noqa: E402
    NOISE_STRETCH_MV,
    NOISE_TARGET_MV,
    NoiseResult,
)
from offset import (  # noqa: E402
    PICKOFF_TSTOP_NS,
    _pickoff_deck,
    _pickoff_value,
)
from harness import evidence, pdk, toolchain  # noqa: E402


# The AC bench integrates differential preamp noise from 1 kHz to 1 GHz
# at static bias. The clocked comparator samples through a time-varying
# aperture during evaluate. Relating the two RMS values requires the
# spectral weighting of that aperture. ngspice-46 supports TRNOISE on
# independent sources, so this bench models the device terms as follows.
#
# METHOD -- equivalent-source injection into the FULL committed fragment,
# the standard workaround when the simulator lacks device transient noise,
# used deliberately and with its boundaries stated:
#
#  1. PREAMP term: the existing AC `noise` sub-command already yields the
#     preamp's differential input-referred RMS (1 kHz–1 GHz). Each independent
#     TRNOISE source receives that RMS divided by sqrt(2) in series with its
#     comparator input -- so the noise then propagates through the REAL
#     clocked trajectory of the full fragment (the time-varying part the AC
#     analysis cannot represent), not through a static linearization.
#  2. LATCH FRONT-END term: a NEW AC `.noise` sub-model of the steering
#     pair + strong tail verbatim (gates at the preamp's own static output
#     common mode from stage 1's op point, CLKT at VDD -- the evaluate
#     drive), drains DC-biased through ideal inductors to VDD and AC-loaded
#     only by noiseless capacitors. `inoise_total` under balanced gate drive
#     is the differential gate-referred RMS over the same band.
#     The gate-referred figure is load-capacitance-insensitive (verified
#     5f-40fF: +-0.7%), because capacitors are noiseless and the
#     input-referral divides the load out; the load only shapes onoise.
#     Each steering gate receives that RMS divided by sqrt(2) in series
#     between each preamp output (OUTP1/OUTN1) and the corresponding
#     steering gate -- the exact node pair where latch noise physically
#     enters the decision.
#  3. TRNOISE() semantics were characterized empirically on this exact
#     ngspice build (see `run_trnoise_calibration`): the source emits
#     interpolated Gaussian noise with build-dependent time-domain RMS,
#     updated every `ts`, with independent streams per source. A calibration deck measures the actual injected
#     std at na=1mV and the target amplitudes are scaled off that measured
#     factor, so the record states achieved-vs-target injection rms
#     directly. Correlation time is 0.37ns (~the 1GHz AC integration band's
#     Nyquist interval); the PSD shape mismatch vs. the real shaped device
#     spectra limits the inference from matching total RMS.
#  4. MONTE CARLO, two statistics from the same seeded deck family:
#     a. PICK-OFF MC (primary): N seeds at Vindiff=0, each recording the
#        same v(OUTP)-v(OUTN) pick-off the `offset` sub-command uses, at
#        the same PICKOFF_NS after the evaluate edge. std(pickoff)/gain
#        (gain from the local noise-free calibration) is the total
#        input-referred noise at the pick-off instant, propagated through
#        the real evaluate onset -- devices the AC sub-model omits are
#        present here, and both injected terms ride the true clocked
#        trajectory.
#     b. DECISION-TRANSITION cross-check (regeneration phase): at
#        +/-{0.75, 1.5} * sigma_hat_mv (sigma_hat from (a)) the same deck
#        runs M seeds per point through the FULL evaluate window and
#        records the final latched decision. A binomial probit fit estimates
#        midpoint and width jointly from the signed overdrives.
#        Both statistics cover the injected preamp, steering and tail
#        sources. Reset PMOS, regenerative PMOS and clock-shaper device
#        noise still need decision-referred bounds.
#
# Injection topology note: the steering pair's device lines are re-emitted
# with their GATE terminals moved to injected nodes GST_P/GST_N (via
# `_dut_device_line(name, nodes=...)`, the same node-replacement helper the
# reset counterfactual uses), so the committed sizing still tracks the
# schematic verbatim; the trnoise sources sit in series between OUTP1/OUTN1
# and GST_P/GST_N with DC=0 (no bias disturbance). On the post-layout DUT
# (issue #65) the break is made one element further out -- the gate's own
# parasitic star leg is re-pointed onto GST_P/GST_N and the device line is
# not touched at all -- which is the SAME network by series commutation and
# leaves these two source lines textually identical in both provenances; see
# the POST-LAYOUT DECK SURGERY note in _shared.py, RULE 3.

NOISE_TRAN_TS = 0.37e-9         # trnoise update/correlation interval (s).
# NOT 0.5ns (the 1GHz band's Nyquist interval): a 0.5ns update grid puts a
# noise jump at t=5.0ns EXACTLY -- coincident with the reset->evaluate edge
# -- and the transient solver's timestep collapses there ("Timestep too
# small; time = 5e-09", observed on ngspice-46). 0.37ns keeps the grid off
# every critical instant (updates land at 0.37*k ns, never on 5.0 or 5.1)
# while leaving the injected band (~1.35GHz Nyquist) close to the AC
# integration band; the calibration targets the INTEGRATED rms, which is
# matched in total power, with a different spectral shape. A per-deck retry with a perturbed interval
# (0.41ns, see _run_mc_deck) covers any residual pathological coincidence
# at other seeds/corners.
NOISE_TRAN_GAIN_CAL_MV = (-0.2, -0.1, 0.1, 0.2)  # Local pick-off slope about zero differential input.
NOISE_TRAN_EVALUATE_NS = 20.0   # decision window (b): full separation + metastability margin
NOISE_TRAN_DECIDE_PAIRS = (0.75, 1.5)  # |Vod| points, in units of sigma_hat
NOISE_TRAN_SEEDS_PER_POINT = 64  # decision-transition seeds per (sign, point)
LATCH_NOISE_CL_FF = 10.0        # steering-sub-model drain load (bandwidth only -- noiseless)


NOISE_TRAN_RETRY_TS = 0.41e-9    # perturbed update grid for the per-deck retry


def _decision_deck_name(k: float, sign: int, i: int) -> str:
    """The decision deck's name, which is also its persistence key in a
    resumable campaign's scratch directory -- so the build loop and the
    read-back loop MUST agree on it byte for byte. Single-sourced here."""
    return f"dec_{k:g}_{'+' if sign > 0 else '-'}_{i}".replace(".", "p")


def interval_provenance_line(retried: "list[str] | tuple[str, ...]", unknown: "list[str] | tuple[str, ...]",
                             total: int) -> str:
    """Per-seed update-interval provenance for the record (EE F3).

    Derived from the PERSISTED per-deck grid flag (`NoiseTranCampaign`), never
    from process-local state: a resumed campaign serves earlier chunks' decks
    from disk, so only the store can say which grid each seed solved on. A deck
    whose grid was not recorded makes the statement *unknown*, never *none*."""
    base = f"source interval {NOISE_TRAN_TS:g} s"
    parts = []
    if retried:
        parts.append(f"{len(retried)} of {total} deck(s) were retried at "
                     f"{NOISE_TRAN_RETRY_TS:g} s after a solver failure "
                     f"({', '.join(sorted(retried))}); the retry changes the injected "
                     f"spectrum for those seeds")
    if unknown:
        parts.append(f"the solve grid of {len(unknown)} of {total} deck(s) was not recorded "
                     f"({', '.join(sorted(unknown))}), so whether they were retried is unknown")
    if not parts:
        return (f"every noise-tran deck solved on the source interval "
                f"{NOISE_TRAN_TS:g} s; none was retried at {NOISE_TRAN_RETRY_TS:g} s")
    return f"{base}; " + "; ".join(parts)


def _run_many_ts_retry(builds, scratch_dir: Path, workers: int = 1,
                       retried: "set[str] | None" = None) -> dict[str, str]:
    """Parallel batch of noise-tran decks, each retried once at the
    perturbed update interval on ngspice failure. `builds` is a list of
    (name, build(ts)->deck). First pass runs everything at the default ts
    in parallel; decks that failed are retried individually at the
    perturbed ts (rare, so sequential retry is fine). The retry exists
    because a noise-update jump coinciding with a solver breakpoint can
    collapse the transient timestep (the t=5.0ns exact coincidence that
    ruled out the 0.5ns grid -- see NOISE_TRAN_TS); a different grid with
    identical statistics resolves it. A deck that fails BOTH grids is a
    real failure and propagates. Names retried are added to `retried` (when
    given) so the caller can persist the grid per deck."""
    from concurrent.futures import ThreadPoolExecutor
    results: dict[str, str] = {}
    failed: list[tuple[str, object]] = []
    if workers <= 1:
        for name, build in builds:
            try:
                results[name] = _shared._run(build(NOISE_TRAN_TS), scratch_dir, name)
            except RuntimeError:
                failed.append((name, build))
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(_shared._run, build(NOISE_TRAN_TS), scratch_dir, name): (name, build)
                       for name, build in builds}
            for future in futures:
                name, build = futures[future]
                try:
                    results[name] = future.result()
                except RuntimeError:
                    failed.append((name, build))
    for name, build in failed:
        results[name] = _shared._run(build(NOISE_TRAN_RETRY_TS), scratch_dir, name)
        if retried is not None:
            retried.add(name)
    return results


def per_side_rms_from_differential(differential_rms_v: float) -> float:
    """Per-side RMS for an equal, independent TRNOISE pair whose differential
    variance equals the stage's differential AC anchor:
    Var(n_p - n_n) = Var(n_p) + Var(n_n) = 2 * sigma_side^2 = sigma_diff^2,
    so sigma_side = sigma_diff / sqrt(2) (issue #503)."""
    return differential_rms_v / math.sqrt(2.0)


def _calibration_transient(ts: float) -> str:
    """Resolve each source update and sample both calibration benches on an even grid."""
    step = ts / 32
    return f"tran {step:g} {100000 * ts:g} 0 {step:g}"


def _trnoise_calibration_deck(na: float, ts: float) -> str:
    """Measure the actual injected time-domain std of a TRNOISE(na, ts, 0, 0)
    source on this ngspice build -- ngspice's manual states the parameter
    semantics only loosely for this source, so the campaign calibrates it
    empirically instead of trusting a formula (the record prints the
    achieved-vs-target rms). The deck drives a 1-ohm resistor from the
    source and reports mean/std of v(n1) computed inside ngspice, so the
    returned log parses to one `cal_std =` line."""
    return "\n".join([
        f"* trnoise injection calibration -- na={na} ts={ts}",
        ".options rndseed=41",
        f"V1 n1 0 DC 0 TRNOISE({na:g} {ts:g} 0 0)",
        "R1 n1 0 1",
        ".control",
        _calibration_transient(ts),
        "linearize v(n1)",
        "let m = mean(v(n1))",
        "let s = sqrt(mean((v(n1)-m)*(v(n1)-m)))",
        "echo cal_std=$&s",
        ".endc",
        ".end",
    ]) + "\n"


def _trnoise_pair_calibration_deck(na: float, ts: float) -> str:
    """Verify both per-side and DIFFERENTIAL RMS of an equal, independent
    pair of TRNOISE(na, ts, 0, 0) sources directly in ngspice (issue #503).

    Two independent sources drive 1-ohm resistors onto n1 and n2; ngspice
    reports std(v(n1)), std(v(n2)), std(v(n1) - v(n2)), and their sample
    correlation so each pair's achieved differential RMS is measured rather
    than assumed from a single-source run."""
    return "\n".join([
        f"* trnoise pair injection calibration -- na={na} ts={ts}",
        ".options rndseed=41",
        f"V1 n1 0 DC 0 TRNOISE({na:g} {ts:g} 0 0)",
        f"V2 n2 0 DC 0 TRNOISE({na:g} {ts:g} 0 0)",
        "R1 n1 0 1",
        "R2 n2 0 1",
        ".control",
        _calibration_transient(ts),
        "linearize v(n1) v(n2)",
        "let m1 = mean(v(n1))",
        "let m2 = mean(v(n2))",
        "let s1 = sqrt(mean((v(n1)-m1)*(v(n1)-m1)))",
        "let s2 = sqrt(mean((v(n2)-m2)*(v(n2)-m2)))",
        "let d = v(n1) - v(n2)",
        "let md = mean(d)",
        "let sd = sqrt(mean((d-md)*(d-md)))",
        "let corr = mean((v(n1)-m1)*(v(n2)-m2))/(s1*s2)",
        "echo cal_std_p=$&s1",
        "echo cal_std_n=$&s2",
        "echo cal_std_diff=$&sd",
        "echo cal_corr=$&corr",
        ".endc",
        ".end",
    ]) + "\n"


def _pair_calibration(logs: dict[str, str], tag: str) -> tuple[float, float]:
    """Read mean per-side and differential RMS from the archived pair log."""
    name = f"injcal_{tag}"
    values = {}
    for line in logs.get(name, "").splitlines():
        key, _, value = line.strip().partition("=")
        if key in ("cal_std_p", "cal_std_n", "cal_std_diff"):
            try:
                values[key] = float(value)
            except ValueError as exc:
                raise RuntimeError(f"{name}: invalid {key}={value!r}") from exc
    for key in ("cal_std_p", "cal_std_n", "cal_std_diff"):
        if key not in values or not math.isfinite(values[key]) or values[key] < 0:
            raise RuntimeError(f"{name}: missing or invalid RMS measurement {key}")
    return (values["cal_std_p"] + values["cal_std_n"]) / 2, values["cal_std_diff"]


def run_trnoise_calibration(quiet: bool = False) -> float:
    """Return the measured std-per-unit-na of the TRNOISE source at the
    campaign's correlation time, measured on a uniform time grid."""
    with tempfile.TemporaryDirectory(prefix="comparator-decision-trncal-") as scratch:
        scratch_dir = Path(scratch)
        log_text = _shared._run(_trnoise_calibration_deck(1e-3, NOISE_TRAN_TS), scratch_dir, "trncal")
    factor = float("nan")
    for line in log_text.splitlines():
        if line.strip().startswith("cal_std="):
            factor = float(line.split("=")[1].strip()) / 1e-3
    if not math.isfinite(factor) or factor <= 0:
        raise RuntimeError(f"trnoise calibration failed to parse: {log_text[-400:]}")
    if not quiet:
        print(f"  trnoise calibration: std = {factor:.4f} x na (na in volts, ts={NOISE_TRAN_TS:g}s)")
    return factor


def _latch_front_end_block() -> tuple[str, tuple[str, str]]:
    """The three-device steering+tail sub-model, plus the pair of nodes its
    gate drives attach to.

    Schematic: the three named device lines, re-emitted verbatim from the
    committed fragment with their gates on GST_P/GST_N -- byte-identical to
    what this deck has always inlined, driven at GST_P/GST_N.

    Post-layout (issue #65): the committed LATCH FRONT-END PARTITION
    (`layout/comparator.pex-latch.spice`, emitted by `layout/extract_pex.py`
    alongside the preamp partition it already emitted, and selected there by
    the same kind of connectivity rule -- "every device on the latch tail
    node TAIL2" -- rather than by a name list), verbatim, driven at OUTP1 /
    OUTN1.

    NOTE this deck needs no terminal move at all, and deliberately makes
    none. GST_P/GST_N exist on the schematic side only because the three
    device lines are lifted out of a fragment where their gates name the
    preamp outputs; in this sub-model there IS no preamp, so "the gate net"
    is the drive point. On the extracted side that net is already present as
    a hub (`OUTP1`/`OUTN1`) with nothing but the gate's own star leg on it,
    so the ideal drive attaches there directly -- which also keeps the
    gates' extracted leg resistance between the drive and the gate, where
    the layout puts it. (Re-pointing the gate legs onto fresh GST_* nodes
    here would strand `OUTP1`/`OUTN1` as a capacitor-only island with no DC
    path, which is the tell that the terminal-move rules are for the FULL
    fragment's decks, not for a partition that already ends at that net.)
    """
    if _shared.dut_provenance() == "extracted":
        return PEX_LATCH_FRAGMENT.read_text(), ("OUTP1", "OUTN1")
    return "\n".join([
        _dut_device_line("XM_STN_P", nodes=["OUTP", "GST_P", "TAIL2", "GND"]),
        _dut_device_line("XM_STN_N", nodes=["OUTN", "GST_N", "TAIL2", "GND"]),
        _dut_device_line("XM_TAIL2"),
    ]), ("GST_P", "GST_N")


def _noise_tran_dut_block() -> list[str]:
    """The FULL DUT fragment with the steering pair's gates driven from the
    injected nodes GST_P/GST_N, as deck lines.

    The series TRNOISE sources the callers place are always
    `V<x> GST_<s> <gate net> dc 0 TRNOISE(...)` -- the same two lines in both
    provenances -- because _shared.py's RULE 3 inserts on the hub side of the star
    leg, where the gate NET (not a leg node) is what the source's far side
    attaches to.
    """
    if _shared.dut_provenance() == "extracted":
        return _retie_star_legs(
            _dut_lines(),
            [(base, TERMINAL_GATE, node) for base, node, _d, _g in STEERING_GATE_INJECTION],
        ).splitlines()
    injected = {base: (node, drain) for base, node, drain, _g in STEERING_GATE_INJECTION}
    out: list[str] = []
    for raw in _dut_lines().splitlines():
        stripped = raw.strip()
        name = stripped.split()[0] if stripped else ""
        if name in injected:
            gate_node, out_node = injected[name]
            out.append(_dut_device_line(name, nodes=[out_node, gate_node, "TAIL2", "GND"]))
        else:
            out.append(raw)
    return out


def _latch_noise_deck(
    info: pdk.PdkInfo, corner: str, temp_c: float, gate_cm_v: float, cl_ff: float,
    *, drive: str = "balanced",
) -> str:
    """AC `.noise` deck for the latch front-end's differential gate-referred
    noise (stage 2 above): steering pair + strong tail re-emitted verbatim
    from the committed fragment (gates on driven nodes), linearized at the
    preamp's own static output common mode with CLKT at VDD. Uses a balanced
    +0.5/-0.5 differential reference (`Vdiff` AC 1) by default (issue #503),
    matching `_noise_deck` so `inoise_total` is directly the differential
    gate-referred rms."""
    if drive not in ("balanced", "single-ended"):
        raise ValueError(f"unknown latch AC noise drive {drive!r}")
    block, (gate_p, gate_n) = _latch_front_end_block()
    if drive == "balanced":
        stim_lines = [
            "Vdiff VDIFF 0 dc 0 AC 1",
            "Vcm VCM_NODE 0 dc {vcmo}",
            f"Evstp {gate_p} VCM_NODE VDIFF 0 0.5",
            f"Evstn {gate_n} VCM_NODE VDIFF 0 -0.5",
        ]
        ref_src = "Vdiff"
    else:
        stim_lines = [
            f"Vstp {gate_p} 0 dc {{vcmo}} AC 1",
            f"Vstn {gate_n} 0 dc {{vcmo}}",
        ]
        ref_src = "Vstp"
    return "\n".join([
        *_deck_preamble(
            info, corner, temp_c,
            f"* comparator-decision latch front-end gate-referred noise -- "
            f"corner={corner} temp={temp_c}C gate_cm={gate_cm_v:.4f}V drive={drive} (issues #41, #503)",
            params=f" vcmo = {gate_cm_v:.6f}",
        ),
        "Vclkfix CLKT 0 dc {vdd_val}",
        *stim_lines,
        "",
        "* steering pair + strong tail, verbatim device lines (gates on the",
        "* driven GST_* nodes -- the same node-replacement helper the reset",
        "* counterfactual uses)"
        + (
            ""
            if _shared.dut_provenance() != "extracted" else
            f"\n* POST-LAYOUT: the committed latch front-end partition, and the\n"
            f"* gate drive attaches at {gate_p}/{gate_n} -- see "
            "`_latch_front_end_block`"
        ),
        block,
        "",
        "* noiseless loads: ideal inductors DC-bias the drains at VDD while",
        f"* presenting their band as open; shunt caps ({cl_ff:g}fF) shape only",
        "* onoise's bandwidth -- caps are noiseless, so inoise_total (the",
        "* differential gate-referred figure) is load-insensitive (verified 5f-40fF).",
        "Lp OUTP VDD 1",
        "Ln OUTN VDD 1",
        f"Cp OUTP 0 {cl_ff:g}f",
        f"Cn OUTN 0 {cl_ff:g}f",
        "",
        ".control",
        "option sparse",
        "op",
        "print v(TAIL2) v(OUTP) v(OUTN)",
        f"noise v(OUTP,OUTN) {ref_src} dec 20 {NOISE_FSTART_HZ:g} {NOISE_FSTOP_HZ:g} 20",
        "print inoise_total onoise_total",
        ".endc",
        ".end",
    ]) + "\n"


@dataclass
class LatchNoiseResult:
    gate_differential_rms_v: float
    op_tail2_v: float
    log_text: str
    corner: str
    temp_c: float
    gate_cm_v: float
    cl_ff: float
    onoise_rms_v: float = float("nan")
    drive: str = "balanced"


def run_latch_noise(
    corner: str = "tt", temp_c: float = 27.0, gate_cm_v: float = 1.18,
    cl_ff: float = LATCH_NOISE_CL_FF, quiet: bool = False,
    *, drive: str = "balanced",
) -> LatchNoiseResult:
    info = pdk.resolve_or_raise()
    with tempfile.TemporaryDirectory(prefix="comparator-decision-lnoise-") as scratch:
        scratch_dir = Path(scratch)
        deck = _latch_noise_deck(info, corner, temp_c, gate_cm_v, cl_ff, drive=drive)
        log_text = _shared._run(deck, scratch_dir, "latch_noise")
    op_tail2 = gate_rms = onoise = float("nan")
    for line in log_text.splitlines():
        s = line.strip()
        if s.startswith("v(tail2)"):
            op_tail2 = float(s.split("=")[1])
        elif s.startswith("inoise_total"):
            gate_rms = float(s.split("=")[1])
        elif s.startswith("onoise_total"):
            onoise = float(s.split("=")[1])
    if not quiet:
        print(
            f"  latch front-end (differential gate-referred, {drive} drive, {corner}/{temp_c}C): "
            f"inoise_total = {gate_rms * 1000:.6f} mV rms (op TAIL2={op_tail2:.4f}V)"
        )
    return LatchNoiseResult(
        gate_differential_rms_v=gate_rms, op_tail2_v=op_tail2, log_text=log_text,
        corner=corner, temp_c=temp_c, gate_cm_v=gate_cm_v, cl_ff=cl_ff,
        onoise_rms_v=onoise, drive=drive,
    )


def _injection_sources(vindiff_v: float, na_input: float, na_gate: float, ts: float,
                       differential_only: bool) -> tuple[list[str], list[str]]:
    """Project each raw pair onto its differential component for the control."""
    vp, vn = VCM + vindiff_v / 2, VCM - vindiff_v / 2
    inp, inn = ("raw_ip", "raw_in") if differential_only else ("VINP", "VINN")
    gp, gn = ("raw_gp 0", "raw_gn 0") if differential_only else ("GST_P OUTP1", "GST_N OUTN1")
    inputs = [f"Vinp {inp} 0 dc {vp} TRNOISE({na_input:g} {ts:g} 0 0)",
              f"Vinn {inn} 0 dc {vn} TRNOISE({na_input:g} {ts:g} 0 0)"]
    gates = [f"Vstp {gp} dc 0 TRNOISE({na_gate:g} {ts:g} 0 0)",
             f"Vstn {gn} dc 0 TRNOISE({na_gate:g} {ts:g} 0 0)"]
    if differential_only:
        inputs.extend([f"Vcm cm 0 dc {VCM}",
                       "Eip VINP cm raw_ip raw_in 0.5", "Ein VINN cm raw_ip raw_in -0.5"])
        gates.extend(["Egp GST_P OUTP1 raw_gp raw_gn 0.5", "Egn GST_N OUTN1 raw_gp raw_gn -0.5"])
    return inputs, gates


def _noise_tran_pickoff_deck(
    info: pdk.PdkInfo, corner: str, temp_c: float, vindiff_mv: float, seed: int,
    na_input: float, na_gate: float, log_name: str, ts: float = NOISE_TRAN_TS,
    *, differential_only: bool = False,
) -> str:
    """One noise-seeded pick-off transient (statistic (a) above): the full
    committed fragment, inputs driven through per-side trnoise sources of
    the calibrated preamp rms, steering gates driven through per-side
    trnoise sources of the calibrated latch rms."""
    inputs, gates = _injection_sources(vindiff_mv / 1000.0, na_input, na_gate, ts, differential_only)
    evaluate_ns = PICKOFF_TSTOP_NS - RESET_NS - RESET_TR_NS
    period_ns = RESET_NS + RESET_TR_NS + evaluate_ns + 10.0
    lines = [
        *_deck_preamble(
            info, corner, temp_c,
            f"* comparator-decision noise-tran pick-off -- vindiff={vindiff_mv}mV "
            f"seed={seed} corner={corner} temp={temp_c}C (issue #41)",
            rndseed=seed,
        ),
        _clock_stimulus(evaluate_ns, period_ns),
        *inputs,
        "",
        "* full committed fragment, with the steering pair's gates moved to",
        "* the injected nodes GST_P/GST_N (sizing verbatim; the series",
        "* trnoise sources carry the latch front-end's gate-referred rms):",
    ]
    lines += _noise_tran_dut_block()
    lines += [
        "",
        *gates,
        "",
        ".control",
        f"tran 0.002n {PICKOFF_TSTOP_NS}n",
        f"wrdata {log_name}.csv v(OUTP) v(OUTN)",
        ".endc",
        ".end",
    ]
    return "\n".join(lines) + "\n"


def _noise_tran_decision_deck(
    info: pdk.PdkInfo, corner: str, temp_c: float, vindiff_mv: float, seed: int,
    na_input: float, na_gate: float, log_name: str, ts: float = NOISE_TRAN_TS,
    *, differential_only: bool = False,
) -> str:
    """One noise-seeded full-decision transient (statistic (b) above): same
    injection topology as the pick-off deck, but the full evaluate window
    (NOISE_TRAN_EVALUATE_NS) so the final latched decision is recorded."""
    inputs, gates = _injection_sources(vindiff_mv / 1000.0, na_input, na_gate, ts, differential_only)
    period_ns = RESET_NS + RESET_TR_NS + NOISE_TRAN_EVALUATE_NS + 10.0
    lines = [
        *_deck_preamble(
            info, corner, temp_c,
            f"* comparator-decision noise-tran decision -- vindiff={vindiff_mv}mV "
            f"seed={seed} corner={corner} temp={temp_c}C (issue #41)",
            rndseed=seed,
        ),
        _clock_stimulus(NOISE_TRAN_EVALUATE_NS, period_ns),
        *inputs,
        "",
        "* full committed fragment, steering gates on injected nodes (see",
        "* the pick-off deck above for the topology note):",
    ]
    lines += _noise_tran_dut_block()
    lines += [
        "",
        *gates,
        "",
        ".control",
        f"tran 0.01n {RESET_NS + RESET_TR_NS + NOISE_TRAN_EVALUATE_NS}n",
        f"wrdata {log_name}.csv v(OUTP) v(OUTN)",
        ".endc",
        ".end",
    ]
    return "\n".join(lines) + "\n"


def _decision_from_csv(csv_path: Path) -> int | None:
    """Final latched decision from a decision-window wrdata csv: +1 if
    OUTP-OUTN > 0 at the last sample, -1 if < 0, None if the run never
    separated (unresolved metastability inside the window)."""
    t, outp, outn = toolchain.read_wrdata_csv(csv_path, 2)
    diff = outp[-1] - outn[-1]
    if diff > 0.1:
        return 1
    if diff < -0.1:
        return -1
    return None


_NORMAL_DIST = statistics.NormalDist()


def fit_decision_transition(points: list[dict]) -> tuple[float, float]:
    """Fit P(OUTP wins | v) = Phi((v - midpoint) / sigma), in mV.

    Use all signed binomial counts, including saturated levels. Unresolved
    decisions are censored with unknown sign. Withhold both estimates when
    censoring or separation prevents a finite, increasing transition fit.
    """
    unavailable = (math.nan, math.nan)
    if not points or any(p["unresolved"] for p in points):
        return unavailable
    counts = [(sign * p["v_mv"], p[key], p["m"] - p[key])
              for p in points for sign, key in ((1, "plus_ones"), (-1, "minus_ones"))]
    wins = [x for x, ones, _ in counts if ones]
    losses = [x for x, _, zeros in counts if zeros]
    if not wins or not losses or min(wins) >= max(losses) or max(wins) <= min(losses):
        return unavailable

    # Scale x so a unit step has the same probit scale at either endpoint.
    scale = max(abs(x) for x, _, _ in counts)
    counts = [(x / scale, ones, zeros) for x, ones, zeros in counts]
    intercept = slope = 0.0
    for _ in range(100):
        score0 = score1 = info00 = info01 = info11 = 0.0
        for x, ones, zeros in counts:
            z = intercept + slope * x
            p = 0.5 * math.erfc(-z / math.sqrt(2))
            q = 0.5 * math.erfc(z / math.sqrt(2))
            density = _NORMAL_DIST.pdf(z)
            if p * q == 0:
                if (p == 0 and ones) or (q == 0 and zeros):
                    return unavailable
                continue
            score = (ones * q - zeros * p) * density / (p * q)
            weight = (ones + zeros) * density * density / (p * q)
            score0 += score
            score1 += x * score
            info00 += weight
            info01 += x * weight
            info11 += x * x * weight
        det = info00 * info11 - info01 * info01
        if det <= 0:
            return unavailable
        di = (info11 * score0 - info01 * score1) / det
        ds = (info00 * score1 - info01 * score0) / det
        step = max(1.0, abs(di) + abs(ds))
        intercept += di / step
        slope += ds / step
        if abs(di) + abs(ds) < 1e-9:
            if slope <= 1e-12:
                return unavailable
            sigma = scale / slope
            return -intercept * sigma, sigma
    return unavailable


def pair_sigma_mv(v_mv: float, plus_ones: int, plus_n: int, minus_ones: int, minus_n: int) -> float:
    """Exact two-level probit width for a resolved pair with finite quantiles."""
    if not (0 < plus_ones < plus_n and 0 < minus_ones < minus_n):
        return math.nan
    dz = _NORMAL_DIST.inv_cdf(plus_ones / plus_n) - _NORMAL_DIST.inv_cdf(minus_ones / minus_n)
    return 2 * v_mv / dz if dz > 0 else math.nan


@dataclass
class NoiseTranResult:
    corner: str
    temp_c: float
    preamp: NoiseResult
    latch: LatchNoiseResult
    trnoise_factor: float
    na_input: float
    na_gate: float
    cal_achieved_input_rms_v: float
    cal_achieved_gate_rms_v: float
    cal_achieved_input_diff_rms_v: float
    cal_achieved_gate_diff_rms_v: float
    gain_v_per_v: float
    gain_cal_points: list[tuple[float, float]]
    pickoff_diffs: list[float]          # v(OUTP)-v(OUTN) at pick-off, per seed
    sigma_pickoff_mv: float
    sigma_pickoff_ci90_mv: tuple[float, float]
    decision_points: list[dict]         # per |vod| point: {v_mv, plus_ones, minus_ones, unresolved, m}
    sigma_decision_mv: float            # binomial probit width at a fitted midpoint
    logs: dict[str, str] = field(default_factory=dict)
    interval_provenance: str = ""
    decision_midpoint_mv: float = math.nan
    differential_only: bool = False


# ---------------------------------------------------------------------------
# Chunked / resumable noise-tran campaigns (issue #100)
# ---------------------------------------------------------------------------
#
# WHY THIS EXISTS. A full-N post-layout `noise-tran` corner is
# `4 gaincal + N + 4 x seeds-per-point` decks -- 388 of them at N=128/64 --
# and this host kills any single agent command at ~60 minutes (measured by
# issue #89; see README "A second host cost"). At the measured ~35-285 s per
# deck that is an order of magnitude over the ceiling, so a full-N corner
# CANNOT run as one command here, and a run killed by the ceiling wrote no
# record at all: issue #89 spent 59.5 minutes and committed nothing.
#
# Issue #95 chose between the three ways out (a resumable/chunked runner, a
# different execution host, or redefining "full N" below 128) and picked the
# runner. This is it: `--resume-dir` persists each deck's DERIVED SCALAR as
# soon as that deck completes, and `--chunk-decks` / `--chunk-seconds` stop
# an invocation cleanly while it is still inside the ceiling. A full-N corner
# then becomes a documented SEQUENCE of identical sub-ceiling commands.
#
# TWO PROPERTIES THIS IS BUILT AROUND, because the campaign's value depends
# on them and neither is self-evident from the flags:
#
#  1. Chunking preserves every completed observation. The overdrives depend
#     on the complete, persisted pick-off set. Chunked and unchunked runs use
#     the same arithmetic for the same observations. A deck's rndseed names a
#     trial; fresh ngspice processes can draw different TRNOISE waveforms.
#  2. AN INCOMPLETE CAMPAIGN MUST WRITE NO RECORD. The "a killed run produces
#     no record" property is a safety property, not an accident: a partial
#     record would state an N on its face that its own statistics were not
#     computed at. So an invocation that stops on its own budget raises
#     `NoiseTranCampaignIncomplete` INSTEAD of returning a result, which
#     means `--record` cannot fire; the CLI turns that into exit status
#     `NOISE_TRAN_INCOMPLETE_EXIT` and a progress line.
#
# WHAT IS PERSISTED, and what deliberately is not. Per deck: the one derived
# scalar the statistics consume (`_pickoff_value()`'s pick-off difference, or
# `_decision_from_csv()`'s latched decision), written atomically to
# `<resume-dir>/decks/<key>.json`. NOT the deck's raw ngspice log or csv:
# those are scratch, no record has ever cited a per-seed Monte Carlo log, and
# keeping 388 of them would make the scratch dir the campaign's largest
# artifact for no evidentiary gain. The three logs a record DOES embed
# (`latch_noise`, `injcal_input`, `injcal_gate`) belong to the AC/calibration
# preamble, which is persisted whole in `<resume-dir>/preamble.json` -- so a
# resumed chunk reuses the identical injection amplitudes rather than
# re-deriving them, and the record's netlist snapshot (built from `na_input`
# / `na_gate`) is bit-identical to the unchunked one's.
# Schema 2 (issue #503): per-side TRNOISE amplitudes are derived as
# differential_rms / sqrt(2) from balanced-drive AC anchors for both preamp
# inputs and steering gates, so a resumed run can never combine schema-1
# (un-divided) decks with schema-2 decks.
# Schema 3 (EE F3): each Monte Carlo deck's payload carries `retried` (whether
# it solved on the perturbed grid), so the record's interval provenance is
# derived from the store across resumed invocations; a schema-2 directory has
# no such flag and is refused rather than read as "none retried".
# Schema 4 changes the calibration time grid and the pick-off gain used to set decision overdrives.
NOISE_TRAN_CAMPAIGN_SCHEMA = 4
INJECTION_NORMALIZATION = "diff_over_sqrt2_per_side"
NOISE_TRAN_INCOMPLETE_EXIT = 3


class NoiseTranCampaignIncomplete(_shared.CampaignIncomplete):
    """A chunked invocation stopped on its own budget with decks outstanding.

    Raised INSTEAD of returning a `NoiseTranResult`, so no caller can write
    a record from a partial campaign. The scratch directory is left valid and
    resumable: re-running the identical command continues from here.
    """


class NoiseTranCampaign(_shared.ResumableCampaign):
    """Per-deck result store for one `noise-tran` campaign: the shared
    `ResumableCampaign` machinery (issue #429) over this bench's deck set.

    The campaign KEY is what makes a scratch directory safe to point a
    second command at: corner, temperature, N, seeds/point, DUT provenance
    and the DUT fragment's own sha256 are recorded in `<root>/campaign.json`,
    and a mismatch is refused loudly rather than silently mixing two
    campaigns' decks into one record. The fragment hash is in there for the
    same reason every record carries it: a resumed campaign whose netlist
    changed underneath it is not one campaign.

    What is specific here: the schema, the deck count (gain calibration +
    pick-off MC + both signs of both decision points), the payload shape
    (the derived value ONLY -- see "WHAT IS PERSISTED" above), the +/- file
    keys, and the AC/calibration preamble store below.
    """

    _SCHEMA = NOISE_TRAN_CAMPAIGN_SCHEMA
    _incomplete = NoiseTranCampaignIncomplete
    _label = "noise-tran"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.just_retried: set[str] = set()      # retried in THIS invocation
        self.deck_retried: dict[str, bool | None] = {}   # every MC deck seen; None = unrecorded

    @property
    def preamble_path(self) -> Path:
        return self.root / "preamble.json"

    @staticmethod
    def _file_key(name: str) -> str:
        """Deck name -> filename stem. The decision decks' names carry the
        overdrive SIGN as a literal `+`/`-`; both are spelled out so the
        stem is portable and a `+` can never be read as a `-`."""
        return name.replace("+", "plus").replace("-", "minus")

    # --- reading / writing one deck's derived value -----------------------

    @staticmethod
    def _is_mc_deck(name: str) -> bool:
        return name.startswith(("po_", "dec_"))

    def load_deck(self, name: str):
        if self.root is None:
            return _shared._MISSING
        blob = self._load_json(self._deck_path(name))
        if (blob is _shared._MISSING or not isinstance(blob, dict)
                or "value" not in blob):
            return _shared._MISSING
        if self._is_mc_deck(name):
            flag = blob.get("retried")
            self.deck_retried[name] = flag if isinstance(flag, bool) else None
        return blob["value"]

    def store_deck(self, name: str, value, log: str) -> None:
        # The raw log is deliberately NOT persisted (see "WHAT IS
        # PERSISTED" above); the signature keeps it so the shared dispatch
        # loop can hand every campaign its batch logs.
        payload = {"deck": name, "value": value}
        if self._is_mc_deck(name):
            payload["retried"] = name in self.just_retried
            self.deck_retried[name] = payload["retried"]
        if self.root is None:
            return
        self._store_json(self._deck_path(name), payload)

    def interval_provenance_line(self) -> str:
        """Provenance of every Monte Carlo deck this campaign resolved,
        whichever invocation ran it (loaded decks carry their stored flag)."""
        retried = [n for n, f in self.deck_retried.items() if f is True]
        unknown = [n for n, f in self.deck_retried.items() if f is None]
        return interval_provenance_line(retried, unknown, len(self.deck_retried))

    def load_preamble(self):
        if self.root is None:
            return _shared._MISSING
        return self._load_json(self.preamble_path)

    def store_preamble(self, payload: dict) -> None:
        if self.root is None:
            return
        self._store_json(self.preamble_path, payload)

    # --- progress ----------------------------------------------------------

    def total_decks(self) -> int:
        """Every deck this campaign will ever run: the gain calibration, the
        pick-off MC, and both signs of both decision points."""
        return (
            len(NOISE_TRAN_GAIN_CAL_MV)
            + int(self.key.get("n_pickoff", 0))
            + 2 * len(NOISE_TRAN_DECIDE_PAIRS) * int(self.key.get("seeds_per_point", 0))
        )


def run_noise_tran(
    corner: str = "tt", temp_c: float = 27.0, n_pickoff: int = 128,
    seeds_per_point: int = NOISE_TRAN_SEEDS_PER_POINT, quiet: bool = False,
    jobs: int = 1, resume_dir: Path | None = None,
    chunk_decks: int | None = None, chunk_seconds: float | None = None,
    *, differential_only: bool = False,
) -> NoiseTranResult:
    info = pdk.resolve_or_raise()
    campaign = NoiseTranCampaign(
        root=resume_dir,
        key={
            "corner": corner,
            "temp_c": float(temp_c),
            "n_pickoff": int(n_pickoff),
            "seeds_per_point": int(seeds_per_point),
            "dut": dut_provenance(),
            "netlist_sha256": evidence.sha256_file(_dut_fragment()),
            **({"differential_only": True} if differential_only else {}),
            "injection_normalization": INJECTION_NORMALIZATION,
        },
        chunk_decks=chunk_decks, chunk_seconds=chunk_seconds, quiet=quiet,
    )
    logs: dict[str, str] = {}

    with tempfile.TemporaryDirectory(prefix="comparator-decision-noisetran-") as scratch:
        scratch_dir = Path(scratch)

        # --- AC / calibration preamble (stages 1-3 + the injection-rms
        # verification decks). Persisted as ONE unit: it is what fixes the
        # injected amplitudes, so a resumed chunk MUST reuse it verbatim
        # rather than re-derive it, and the four logs a record embeds come
        # from here.
        preamble = campaign.load_preamble()
        if preamble is not _shared._MISSING:
            if preamble.get("injection_normalization") != INJECTION_NORMALIZATION:
                raise RuntimeError(
                    f"--resume-dir {campaign.root} holds a preamble from a DIFFERENT "
                    f"injection normalization ({preamble.get('injection_normalization')!r} "
                    f"vs {INJECTION_NORMALIZATION!r}) -- use a fresh --resume-dir"
                )
        if preamble is _shared._MISSING:
            # Stage 1: preamp differential input-referred rms + its op point (gate CM for stage 2).
            preamp = noise.run_noise(corner=corner, temp_c=temp_c, quiet=quiet)
            logs["preamp_noise"] = preamp.log_text
            # Stage 2: latch front-end differential gate-referred rms, biased at the preamp's mean output CM.
            # Mean of the two outputs: a symmetric proxy must not bias both gates at one side's DC (EE F2).
            gate_cm = 0.5 * (preamp.op_outp1_v + preamp.op_outn1_v)
            latch = run_latch_noise(corner=corner, temp_c=temp_c, gate_cm_v=gate_cm, quiet=quiet)
            logs["latch_noise"] = latch.log_text
            # Stage 3: calibrate TRNOISE std-per-na, then derive independent per-side
            # amplitudes so each pair's differential variance equals its AC anchor:
            # Var(n_p - n_n) = 2 * sigma_side^2 = sigma_diff^2 -> sigma_side = sigma_diff / sqrt(2).
            factor = run_trnoise_calibration(quiet=quiet)
            target_input_side_v = per_side_rms_from_differential(preamp.differential_rms_v)
            target_gate_side_v = per_side_rms_from_differential(latch.gate_differential_rms_v)
            na_input = target_input_side_v / factor
            na_gate = target_gate_side_v / factor
            if not quiet:
                print(
                    f"  injection amplitudes (per-side = diff / sqrt(2)): "
                    f"input na={na_input:g}V (target {target_input_side_v * 1000:.4f} mV/side -> "
                    f"{preamp.differential_rms_v * 1000:.4f} mV diff), "
                    f"gate na={na_gate:g}V (target {target_gate_side_v * 1000:.4f} mV/side -> "
                    f"{latch.gate_differential_rms_v * 1000:.4f} mV diff)"
                )
            # Pair injection-rms verification decks: two independent trnoise
            # sources into 1-ohm loads, one pair per amplitude, measuring both
            # per-side std and achieved differential std(v(n1)-v(n2)) directly.
            for tag, na in (("input", na_input), ("gate", na_gate)):
                cal_deck = _trnoise_pair_calibration_deck(na, NOISE_TRAN_TS)
                vlog = _shared._run(cal_deck, scratch_dir, f"injcal_{tag}")
                logs[f"injcal_{tag}"] = vlog
        else:
            preamp = NoiseResult(**preamble["preamp"])
            latch = LatchNoiseResult(**preamble["latch"])
            factor = preamble["trnoise_factor"]
            na_input = preamble["na_input"]
            na_gate = preamble["na_gate"]
            logs.update(preamble["logs"])
            if not quiet:
                print(
                    f"  resumed the AC/calibration preamble from {campaign.root} "
                    f"(input na={na_input:g}V, gate na={na_gate:g}V) -- the "
                    f"injected amplitudes are the first invocation's, verbatim"
                )

        input_side, input_diff = _pair_calibration(logs, "input")
        gate_side, gate_diff = _pair_calibration(logs, "gate")
        if preamble is _shared._MISSING:
            if not quiet:
                print(
                    f"  pair calibration achieved diff: input {input_diff * 1000:.4f} mV "
                    f"(target {preamp.differential_rms_v * 1000:.4f} mV), "
                    f"gate {gate_diff * 1000:.4f} mV "
                    f"(target {latch.gate_differential_rms_v * 1000:.4f} mV)"
                )
            campaign.store_preamble({
                "injection_normalization": INJECTION_NORMALIZATION,
                "preamp": dataclasses.asdict(preamp),
                "latch": dataclasses.asdict(latch),
                "trnoise_factor": factor,
                "na_input": na_input,
                "na_gate": na_gate,
                "achieved": {"input": input_side, "gate": gate_side},
                "achieved_diff": {"input": input_diff, "gate": gate_diff},
                "logs": logs,
            })

        # Sample the noise-free transfer on either side of the zero-input
        # pick-off. The extracted DUT can have a nonzero output at zero input.
        def _cal_build(vindiff_mv: float):
            def build(ts: float) -> str:
                return _pickoff_deck(
                    info, corner, temp_c, vindiff_mv, f"gaincal_{vindiff_mv}mV",
                )
            return build

        cal_values = campaign.resolve(
            "gain calibration",
            [(f"gaincal_{v}mV", _cal_build(v)) for v in NOISE_TRAN_GAIN_CAL_MV],
            extract=lambda name: _pickoff_value(scratch_dir / f"{name}.csv"),
            run_batch=lambda batch: _shared._run_many(
                [(name, build(NOISE_TRAN_TS)) for name, build in batch],
                scratch_dir, jobs,
            ),
            jobs=jobs, logs=logs,
        )
        gain_cal_points = [
            (v / 1000.0, cal_values[f"gaincal_{v}mV"]) for v in NOISE_TRAN_GAIN_CAL_MV
        ]
        # The signed inputs have zero mean, so fitting a free intercept gives
        # this slope even when systematic offset shifts every pick-off value.
        mean_output = statistics.mean(y for _, y in gain_cal_points)
        gain = sum(x * (y - mean_output) for x, y in gain_cal_points) / sum(
            x * x for x, _ in gain_cal_points
        )
        if not quiet:
            print(f"  gain = {gain:.4f} V/V (from {len(gain_cal_points)} calibration points)")

        def _mc_batch(batch):
            return _run_many_ts_retry(batch, scratch_dir, jobs, retried=campaign.just_retried)

        # Statistic (a): pick-off MC at Vindiff=0, n_pickoff seeds.
        seed_base = 10_000

        def _po_build(i: int):
            def build(ts: float) -> str:
                return _noise_tran_pickoff_deck(
                    info, corner, temp_c, 0.0, seed_base + i,
                    na_input, na_gate, f"po_{i}", ts=ts, differential_only=differential_only,
                )
            return build

        po_builds = [(f"po_{i}", _po_build(i)) for i in range(n_pickoff)]
        po_values = campaign.resolve(
            "pick-off MC", po_builds,
            extract=lambda name: _pickoff_value(scratch_dir / f"{name}.csv"),
            run_batch=_mc_batch, jobs=jobs, logs=logs,
        )
        pickoff_diffs = [po_values[f"po_{i}"] for i in range(n_pickoff)]
        sigma_pickoff_v = (
            statistics.pstdev([d / gain for d in pickoff_diffs]) if n_pickoff > 1 else float("nan")
        )
        # Central 90% bootstrap interval on the input-referred sigma: order
        # statistics 50 and 950 of 1,000 resamples (0-based indices 49 and 949,
        # 5th and 95th percentiles -- stdlib random; issue #503).
        import random as _random
        rng = _random.Random(20260922)
        referred = [d / gain for d in pickoff_diffs]
        boot = []
        for _ in range(1000):
            sample = rng.choices(referred, k=len(referred))
            boot.append(statistics.pstdev(sample))
        boot.sort()
        ci = (boot[49] * 1000, boot[949] * 1000)
        if not quiet:
            print(
                f"  pick-off MC: N={n_pickoff} -> sigma_in = {sigma_pickoff_v * 1000:.4f} mV "
                f"(central 90% bootstrap interval [{ci[0]:.4f}, {ci[1]:.4f}] mV; "
                f"order statistics 50 and 950 of 1,000)"
            )

        # Statistic (b): decision-transition cross-check at +/-k*sigma_hat.
        sigma_hat_mv = sigma_pickoff_v * 1000
        decision_points: list[dict] = []
        dseed_base = 20_000
        for k in NOISE_TRAN_DECIDE_PAIRS:
            v_mv = k * sigma_hat_mv
            point = {"k": k, "v_mv": v_mv, "m": seeds_per_point,
                     "plus_ones": 0, "minus_ones": 0, "unresolved": 0}
            d_builds = []

            def _dec_build(name: str, vod_mv: float, dseed: int):
                def build(ts: float) -> str:
                    return _noise_tran_decision_deck(
                        info, corner, temp_c, vod_mv, dseed,
                        na_input, na_gate, name, ts=ts, differential_only=differential_only,
                    )
                return build

            for sign in (1, -1):
                for i in range(seeds_per_point):
                    name = _decision_deck_name(k, sign, i)
                    dseed = (dseed_base + int(k * 1000) * 10_000
                             + (seeds_per_point if sign > 0 else 0) + i)
                    d_builds.append((name, _dec_build(name, sign * v_mv, dseed)))
            # The decision points' overdrives are a function of the COMPLETED
            # pick-off set (sigma_hat above), so these deck keys cannot exist
            # -- and this stage cannot start -- until statistic (a) is whole.
            # That is the resume order, not an extra constraint: a chunk that
            # stops inside the pick-off stage simply never names these.
            d_values = campaign.resolve(
                f"decision pair k={k:g}", d_builds,
                extract=lambda name: _decision_from_csv(scratch_dir / f"{name}.csv"),
                run_batch=_mc_batch, jobs=jobs, logs=logs,
            )
            for sign in (1, -1):
                ones = 0
                unresolved = 0
                for i in range(seeds_per_point):
                    name = _decision_deck_name(k, sign, i)
                    dec = d_values[name]
                    if dec is None:
                        unresolved += 1
                    elif dec == 1:
                        ones += 1
                if sign > 0:
                    point["plus_ones"] = ones
                    point["plus_unresolved"] = unresolved
                else:
                    point["minus_ones"] = ones
                    point["minus_unresolved"] = unresolved
            point["unresolved"] = point.get("plus_unresolved", 0) + point.get("minus_unresolved", 0)
            decision_points.append(point)
            if not quiet:
                print(
                    f"  decision pair |v|={v_mv:.4f}mV: p+={point['plus_ones']}/{seeds_per_point} "
                    f"p-={point['minus_ones']}/{seeds_per_point} "
                    f"unresolved (+/-)={point['plus_unresolved']}/{point['minus_unresolved']}"
                )

    midpoint, sigma_decision = fit_decision_transition(decision_points)
    if not quiet:
        if math.isfinite(sigma_decision):
            print(f"  decision fit: midpoint {midpoint:.4f} mV, sigma {sigma_decision:.4f} mV")
        else:
            print(f"  decision fit withheld: {degenerate_cross_check_reason(decision_points)}")

    return NoiseTranResult(
        corner=corner, temp_c=temp_c, preamp=preamp, latch=latch,
        trnoise_factor=factor, na_input=na_input, na_gate=na_gate,
        cal_achieved_input_rms_v=input_side,
        cal_achieved_gate_rms_v=gate_side,
        cal_achieved_input_diff_rms_v=input_diff,
        cal_achieved_gate_diff_rms_v=gate_diff,
        gain_v_per_v=gain, gain_cal_points=gain_cal_points,
        pickoff_diffs=pickoff_diffs,
        sigma_pickoff_mv=sigma_pickoff_v * 1000,
        sigma_pickoff_ci90_mv=ci,
        decision_points=decision_points,
        sigma_decision_mv=sigma_decision, decision_midpoint_mv=midpoint,
        differential_only=differential_only,
        logs=logs,
        interval_provenance=campaign.interval_provenance_line(),
    )


def degenerate_cross_check_reason(points: list[dict]) -> str:
    """Explain why the signed counts do not support a decision width.

    A degenerate pair (p+ == p-, or p+ - p- == 1) carries no sigma
    information, but the three ways of getting there are three different
    physical statements and a record must not assert the wrong one. This
    classifies from the data instead:

      UNRESOLVED   most runs never separated inside the decision window --
                   the overdrive sits under the corner's own
                   resolvable-overdrive floor. (The schematic-level
                   `ss`/-40C record's case.)
      ALL-ONE-WAY  every run decided, and decided the SAME way at BOTH
                   signs -- so a DETERMINISTIC term bigger than the
                   sigma-scaled overdrive (a systematic offset) is setting
                   the outcome, not noise. Noise would have to be comparable
                   to that term to flip anything. This is the post-layout
                   case: issue #65's `tt`/27C run sat entirely inside the
                   layout-induced systematic offset the post-layout `offset`
                   record measured.
      ALL-CORRECT  every run decided, correctly, at both signs -- the
                   overdrive is far ABOVE what noise can flip.

    Issue #65: before this was derived, the record asserted the UNRESOLVED
    wording unconditionally, which was simply untrue of an all-one-way run
    sitting two lines below its own 0-unresolved counts.
    """
    if not points:
        return "no decision pairs were run"
    total = sum(2 * p["m"] for p in points)
    unresolved = sum(p.get("unresolved", 0) for p in points)
    if unresolved == total:
        return (
            f"{unresolved} of {total} runs never separated inside the "
            "decision window: the sigma-scaled overdrives sit below this "
            "corner's own resolvable-overdrive floor, so the pairs carry no "
            "sigma information"
        )
    if unresolved:
        return f"{unresolved} of {total} decisions were unresolved, so their unknown signs could bias the fit"
    one_way = all(
        p["plus_ones"] == p["minus_ones"] == 0 for p in points
    ) or all(
        p["plus_ones"] == p["minus_ones"] == p["m"]
        for p in points
    )
    if one_way:
        side = "negative" if all(p["plus_ones"] == 0 for p in points) else "positive"
        return (
            f"every one of the {total} runs RESOLVED ({unresolved} unresolved) "
            f"and every one of them decided the SAME way -- {side} -- at BOTH "
            "signs of the overdrive, so p+ = p- exactly and the pairs carry no "
            "sigma information. That is not a noise statement and must not be "
            "read as one: it says a DETERMINISTIC term larger than these "
            "sigma-scaled overdrives (tens to hundreds of uV) is setting the "
            "outcome. Compare the systematic input offset the `offset` "
            "sub-command measures at this same corner and provenance before "
            "reading anything else into it"
        )
    all_correct = all(
        p["plus_ones"] == p["m"] and p["minus_ones"] == 0 for p in points
    )
    if all_correct:
        return (
            f"every one of the {total} runs decided CORRECTLY at both signs "
            "(p+ = 1, p- = 0), so the overdrives sit far above anything this "
            "noise can flip and the pairs carry no sigma information"
        )
    return (
        f"the pair counts below ({unresolved} of {total} runs unresolved) "
        "do not identify a finite, increasing transition with a free midpoint"
    )


def two_statistics_line(result: NoiseTranResult) -> str:
    """The record's headline bullet: the pick-off sigma, and either the
    decision cross-check that corroborates it or the data-derived reason
    there is none. Split out of the record writer so the degenerate branch
    can be tested against synthetic counts without an ngspice run."""
    head = (
        f"- **Two statistics, one claim**: (a) pick-off MC at Vindiff=0, "
        f"N={len(result.pickoff_diffs)} seeds, gain "
        f"{result.gain_v_per_v:.4f} V/V -> input-referred sigma "
        f"**{result.sigma_pickoff_mv:.4f} mV** (central 90% bootstrap interval "
        f"[{result.sigma_pickoff_ci90_mv[0]:.4f}, "
        f"{result.sigma_pickoff_ci90_mv[1]:.4f}] mV; order statistics 50 and 950 of 1,000)"
    )
    if result.sigma_decision_mv == result.sigma_decision_mv:
        seeds = result.decision_points[0]["m"] if result.decision_points else 0
        midpoint = (f"fitted midpoint {result.decision_midpoint_mv:.4f} mV"
                    if math.isfinite(result.decision_midpoint_mv) else "midpoint unrecorded")
        return (
            f"{head}; (b) decision-transition cross-check at "
            f"+/-{NOISE_TRAN_DECIDE_PAIRS} sigma_hat, {seeds} "
            f"seeds/sign/point, {midpoint}, "
            f"sigma **{result.sigma_decision_mv:.4f} mV**. "
            f"(b) is reported separately as a decision-threshold cross-check "
            f"of the same injected-source transient model (which omits "
            f"cross-coupled and reset PMOS noise; see Methodology)."
        )
    return (
        f"{head}. (b) The decision-transition cross-check is NOT MEASURABLE at "
        f"these overdrives. {degenerate_cross_check_reason(result.decision_points)}."
    )


def write_noise_tran_evidence(
    result: NoiseTranResult, note: str = "", supersedes: str = "",
) -> Path:
    if result.differential_only:
        raise ValueError("Use the resume directory for the differential-only sensitivity control")
    for tag, side, diff in (
        ("input", result.cal_achieved_input_rms_v, result.cal_achieved_input_diff_rms_v),
        ("gate", result.cal_achieved_gate_rms_v, result.cal_achieved_gate_diff_rms_v),
    ):
        if _pair_calibration(result.logs, tag) != (side, diff):
            raise RuntimeError(f"injcal_{tag}: reported RMS differs from the pair log")
    info, record_id, netlist_sha, record_path, runs_dir = _begin_dut_record(
        "corners",
        netlist_text_fn=lambda info: _noise_tran_pickoff_deck(
            info, result.corner, result.temp_c, 0.0, 10000,
            result.na_input, result.na_gate, "noise_tran_pickoff",
        ),
    )
    for name in ("preamp_noise", "latch_noise", "injcal_input", "injcal_gate"):
        if name in result.logs:
            evidence.write_new_text(runs_dir / f"{name}.log", result.logs[name])

    target_input_side_v = per_side_rms_from_differential(result.preamp.differential_rms_v)
    target_gate_side_v = per_side_rms_from_differential(result.latch.gate_differential_rms_v)

    lines: list[str] = []
    a = lines.append
    lines += _record_header(record_id)
    a(f"- **Corner matrix run**: process=['{result.corner}'], temperature_c=[{result.temp_c}], supply_v=[{VDD}] (1 point)")
    a(
        f"- **Noise methodology**: `tran-noise-mc` (issues #41, #503), clocked "
        f"equivalent-source injection into the FULL committed fragment -- "
        f"independent equal per-side TRNOISE sources at the comparator inputs "
        f"(balanced-drive preamp AC diff anchor: {result.preamp.differential_rms_v * 1000:.4f} mV rms; "
        f"per-side target diff/sqrt(2) = {target_input_side_v * 1000:.4f} mV rms/side) "
        f"and in series with the steering gates (balanced-drive steering+tail AC diff anchor: "
        f"{result.latch.gate_differential_rms_v * 1000:.4f} mV rms; "
        f"per-side target diff/sqrt(2) = {target_gate_side_v * 1000:.4f} mV rms/side, "
        f"load-cap insensitivity verified), propagated through the FULL committed "
        f"fragment's real clocked evaluate trajectory. For an equal independent pair "
        f"Var(n_p - n_n) = 2 * sigma_side^2 = sigma_diff^2. Injected rms calibrated "
        f"on a uniform grid of 32 samples per source interval "
        f"(std = {result.trnoise_factor:.4f} x na; pair-calibrated achieved diff "
        f"{result.cal_achieved_input_diff_rms_v * 1000:.4f} mV input / "
        f"{result.cal_achieved_gate_diff_rms_v * 1000:.4f} mV gate vs the AC diff targets), "
        f"independent-side common-mode RMS = diff target / 2. Source update time {NOISE_TRAN_TS:g}s ("
        f"per-seed provenance: {result.interval_provenance}). Modeled noise sources: preamp devices (+ extracted preamp "
        f"parasitics) and steering pair + latch tail (+ extracted latch front-end "
        f"parasitics). Stated unmodeled/omitted noise sources: the cross-coupled "
        f"regenerative PMOS pair (`XM_LATP_P`/`XM_LATP_N`), the reset PMOS pair "
        f"(`XM_RST_P`/`XM_RST_N`), clock-shaper devices (`XR_CLKS`/`XM_CLKCAP`), "
        f"and thermal noise of extracted resistors outside the AC partitions "
        f"have no equivalent sources in this transient model."
    )
    a(two_statistics_line(result))
    if _shared.dut_provenance() == "extracted":
        a(
            "- **How the injection is made post-layout** (issue #65): on the "
            "extracted netlist each steering device's gate sits on its own "
            "parasitic star leg tied to the `OUTP1`/`OUTN1` hub through that "
            "terminal's share of the net's series resistance, so there is "
            "no node on which to insert a series source by naming the gate "
            "net. The deck therefore RE-POINTS each steering gate's star-leg "
            "resistor from its hub onto the injected nodes `GST_P`/`GST_N`, "
            "so each gate KEEPS its extracted series resistance, and places "
            "the sources `Vstp GST_P OUTP1` / "
            "`Vstn GST_N OUTN1` exactly as the schematic-level deck does; "
            "the device lines and every other extracted element are "
            "byte-identical to the committed fragment. Inserting on this "
            "side of the leg rather than between the gate terminal and its "
            "leg is not a judgement call: a star-leg node carries exactly "
            "one device terminal and exactly one star resistor (asserted "
            "by the deck builder, not assumed), so the leg resistor and an "
            "ideal source are two-terminal elements in series and the two "
            "placements are the same network. For a device the layout draws "
            "as several parallel fingers, every finger is driven from the "
            "one injected node for that device, each keeping its own "
            "re-pointed leg. The star-leg names and the resistance values "
            "are those of the extracted fragment "
            "(`layout/comparator.pex.spice`, the DUT netlist named in this "
            "record's provenance line), not restated here."
        )
        a(
            "- **Where the stage-2 AC anchor comes from post-layout**: the "
            "latch front-end gate-referred rms is measured on the committed "
            "LATCH FRONT-END PARTITION of the extracted netlist "
            "(`layout/comparator.pex-latch.spice` -- steering pair + latch "
            "tail with their extracted parasitics, selected by connectivity "
            "as `every device on the TAIL2 node`), the exact counterpart of "
            "the schematic side's three named device lines, and the "
            "counterpart of the preamp partition the AC `noise` sub-command "
            "already used post-layout."
        )
    if note:
        a(f"- **Note**: {note}")
    overall = "MEASURED" if result.sigma_pickoff_mv == result.sigma_pickoff_mv else "FAIL"
    a(f"- **Overall**: {overall} (informational characterization, not pass/fail -- see Claim)")
    a("")
    a("## Injection calibration")
    a("")
    a("| Injected term | AC diff target (mV rms) | per-side target (diff / sqrt(2), mV rms) | achieved per-side (mV rms) | achieved diff (mV rms) |")
    a("|---|---|---|---|---|")
    a(
        f"| preamp, at comparator inputs | {result.preamp.differential_rms_v * 1000:.4f} | "
        f"{target_input_side_v * 1000:.4f} | {result.cal_achieved_input_rms_v * 1000:.4f} | "
        f"{result.cal_achieved_input_diff_rms_v * 1000:.4f} |"
    )
    a(
        f"| latch front-end, in series with steering gates | {result.latch.gate_differential_rms_v * 1000:.4f} | "
        f"{target_gate_side_v * 1000:.4f} | {result.cal_achieved_gate_rms_v * 1000:.4f} | "
        f"{result.cal_achieved_gate_diff_rms_v * 1000:.4f} |"
    )
    a("")
    a("## AC anchors (this corner)")
    a("")
    a("| Quantity | Value |")
    a("|---|---|")
    a(f"| Preamp differential input-referred (AC `noise` sub-command, balanced drive, 1kHz-1GHz) | {result.preamp.differential_rms_v * 1000:.6f} mV rms |")
    a(f"| Latch front-end differential gate-referred (steering+tail sub-model, balanced drive, same band, gate CM {result.latch.gate_cm_v:.4f}V, op TAIL2 {result.latch.op_tail2_v:.4f}V) | {result.latch.gate_differential_rms_v * 1000:.6f} mV rms |")
    a(f"| Pick-off gain (noise-free local slope at ±0.1 and ±0.2 mV) | {result.gain_v_per_v:.4f} V/V |")
    a("")
    a("| Signed input (mV) | Noise-free differential pick-off (mV) |")
    a("|---:|---:|")
    for vin, vout in result.gain_cal_points:
        a(f"| {1000 * vin:+.4f} | {1000 * vout:+.8f} |")
    a("")
    a("## Pick-off Monte Carlo (statistic (a))")
    a("")
    a("| N | sigma input-referred (mV) | central 90% bootstrap interval (order statistics 50 and 950 of 1,000, mV) |")
    a("|---|---|---|")
    a(
        f"| {len(result.pickoff_diffs)} | {result.sigma_pickoff_mv:.4f} | "
        f"[{result.sigma_pickoff_ci90_mv[0]:.4f}, {result.sigma_pickoff_ci90_mv[1]:.4f}] |"
    )
    a("")
    a("## Decision-transition cross-check (statistic (b))")
    a("")
    a("| Signed overdrive (mV) | Trials | Positive | Negative | Unresolved |")
    a("|---:|---:|---:|---:|---:|")
    for point in result.decision_points:
        for sign, side in ((1, "plus"), (-1, "minus")):
            ones = point[f"{side}_ones"]
            # Legacy result objects can carry only the combined unresolved count.
            unresolved = point.get(f"{side}_unresolved", 0 if point["unresolved"] == 0 else None)
            zeros = point["m"] - ones - unresolved if unresolved is not None else "unknown"
            if unresolved is None:
                unresolved = f"unknown ({point['unresolved']} across both signs)"
            a(f"| {sign * point['v_mv']:+.4f} | {point['m']} | {ones} | {zeros} | {unresolved} |")
    a("")
    diff_rms_pickoff = result.sigma_pickoff_mv
    a(
        f"- **Ratified bound comparison (DR-002)**: the Input-referred noise "
        f"row is RATIFIED at <= {NOISE_TARGET_MV:g} mV rms differential "
        f"(target) / <= {NOISE_STRETCH_MV:g} mV (stretch). At this corner the "
        f"modeled preamp, steering pair and tail give a clocked pick-off sigma "
        f"of {diff_rms_pickoff:.4f} mV differential, which "
        f"{'clears' if diff_rms_pickoff <= NOISE_TARGET_MV else 'does not clear'} the target "
        f"and {'clears' if diff_rms_pickoff <= NOISE_STRETCH_MV else 'does not clear'} the stretch. "
        "Whole-comparator compliance remains open pending decision-referred "
        "bounds for the omitted sources across all seven corners."
    )
    lines.extend(post_layout_delta_lines(
        "noise-tran", result.corner, result.temp_c, result.sigma_pickoff_mv,
    ))
    seeds = result.decision_points[0]["m"] if result.decision_points else 0
    if (_shared.dut_provenance() == "extracted"
            and _shared.baseline_for("noise-tran", result.corner, result.temp_c)):
        a(f"- **Extracted sampling**: {len(result.pickoff_diffs)} pick-off seeds "
          f"and {seeds} seeds/sign/decision point. The schematic counts are "
          "given with the counterpart above.")
    a("")
    return _finalize_record(
        lines, record_path, info, netlist_sha, "noise-tran",
        extra={
            "noise-tran N pickoff": str(len(result.pickoff_diffs)),
            "noise-tran seeds/sign/decision point": str(seeds),
        },
        supersedes=supersedes,
    )
