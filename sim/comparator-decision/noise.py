"""`noise`: input-referred noise via a linearized, loop-broken AC .noise model.

One of the seven experiment modules `run.py` drives; see its docstring for the
experiment as a whole and `_shared.py` for the preamble they share. Moved here
verbatim from run.py by issue #224.
"""

from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

_EXPERIMENT_DIR = str(Path(__file__).resolve().parent)
if _EXPERIMENT_DIR not in sys.path:
    # Siblings of a path-loaded module under a hyphenated directory name: see
    # _shared.py's docstring for why this is how they reach each other.
    sys.path.insert(0, _EXPERIMENT_DIR)

import _shared  # noqa: E402  -- `_shared._run{,_many}` are patch seams
from _shared import (  # noqa: E402
    NOISE_FSTART_HZ,
    NOISE_FSTOP_HZ,
    PEX_PREAMP_FRAGMENT,
    VCM,
    VDD,
    _begin_dut_record,
    _deck_preamble,
    _dut_device_line,
    _finalize_record,
    _record_header,
    post_layout_delta_lines,
)
from harness import evidence, pdk  # noqa: E402


# Methodology (ported from 2AMLogic/sky130-sar-adc, see README.md): the full
# comparator has no stable small-signal operating point once regeneration
# begins (the cross-coupled pair is a positive-feedback loop), so a direct
# `.noise` analysis on the full comparator_core.spice fragment is not
# meaningful. Instead this uses a REDUCED sub-model. Since DR-004 (issue
# #34) the DUT is a static preamplifier ahead of the clocked latch, and the
# reduced sub-model is simply the PREAMP ITSELF, verbatim from the
# committed fragment: preamp tail (gate at VDD), input pair, both poly
# loads, and both OUT1 absorber MOS caps. Unlike every earlier revision of
# this sub-model -- which had to proxy the integration phase of a dynamic
# input stage with diode-connected stand-in loads -- this is a REAL static
# stage: it holds its own DC operating point continuously, exactly as the
# committed design does, so the `.noise` linearization happens at the
# actual always-on bias. The loop break is the omission of everything past
# the preamp outputs (steering pair, latch tail, cross-coupled PMOS, reset
# PMOS): the latch has no steady small-signal state during regeneration,
# and its noise contribution referred to the input is divided by the
# preamp's gain (~13 V/V at the nominal sizing) -- the same division that
# demotes the steering pair's Vth mismatch to a second-order offset term.
# The steering pair's GATE capacitance at OUTx1 is likewise omitted from
# the sub-model's AC load (the absorber caps, which dominate that node's
# capacitance, are included); both omissions are stated here so the record
# inherits them. This remains a deliberate LOWER BOUND on the true
# regeneration-inclusive noise, per the port source's own DR-004.
#
# The AC stimulus (issue #503) uses a BALANCED differential reference: one
# AC=1 reference source `Vdiff` applies +0.5 V to `VINP` and -0.5 V to `VINN`
# around the DC bias `VCM` via ideal noiseless VCVSes (`Evinp`/`Evinn`), so
# `v(VINP) - v(VINN) = 1 V AC` with zero AC common-mode excitation. ngspice's
# `.noise v(outp1,outn1) Vdiff` sums every noisy device across both branches
# (and all extracted parasitics) at the differential output `v(outp1,outn1)`
# and refers that total back to the 1 V differential input `Vdiff`.
# `inoise_total` is therefore ALREADY the differential input-referred rms
# noise voltage -- no extra sqrt(2) factor is applied. (Historically, this
# bench drove `Vinp` alone with AC=1 and multiplied `inoise_total` by sqrt(2),
# double-counting the two branches by 2x in variance; on the symmetric
# schematic circuit, `Vinp`-only and balanced drive produce identical
# `inoise_total`, while on the slightly asymmetric extracted netlist,
# `Vinp`-only mixes in +0.5 * A_{cm->dm}, so balanced drive raises the 1 kHz–1 GHz integrated input RMS
# by 0.137–0.179%. At ff/125 C the Vinp-only gain at 1 kHz is 0.070% higher.)

# The DR-002-ratified Input-referred noise row's bounds -- recorded here so
# the record states its own comparison against the ratified row (values cite
# DR-002 Decision 2: target <= 1.0 mV rms, stretch <= 0.6 mV rms, differential).
NOISE_TARGET_MV = 1.0
NOISE_STRETCH_MV = 0.6
NOISE_DRIVES = ("balanced", "vinp-only")


def grade_noise_bounds(differential_rms_v: float) -> tuple[bool, bool]:
    """Grade differential input-referred noise RMS (in V) against DR-002's
    target and stretch bounds after converting V to mV and BEFORE rounding."""
    rms_mv = differential_rms_v * 1000.0
    return rms_mv <= NOISE_TARGET_MV, rms_mv <= NOISE_STRETCH_MV

VBIAS_NOTE = (
    "reduced sub-model of the DR-004 static preamplifier: preamp tail "
    "(gate at VDD) + input pair + both poly loads + both OUT1 absorber MOS "
    "caps, all re-emitted verbatim from the committed fragment; everything "
    "past the preamp outputs (steering pair, latch tail, cross-coupled "
    "PMOS, reset PMOS) omitted -- that is the loop break. Unlike the "
    "pre-DR-004 integration-phase proxy (diode-connected stand-in loads on "
    "a dynamic input stage), this stage holds its own real continuous DC "
    "operating point; noise taken at v(OUTP1,OUTN1)"
)
VBIAS_NOTE_PEX = (
    VBIAS_NOTE
    + ". POST-LAYOUT form: the same loop break applied to the EXTRACTED "
    "netlist instead of to the schematic fragment's device lines -- "
    "`layout/comparator.pex-preamp.spice`, generated by "
    "`layout/extract_pex.py` by dropping every extracted device that "
    "touches a latch net (CLK/CLKT/TAIL2/OUTP/OUTN) together with those "
    "nets' parasitics, and asserting that exactly the nine expected drawn "
    "devices survive (tail, four input-pair fingers, two poly loads, two "
    "absorber caps). The surviving nets keep their full extracted lumped-RC "
    "parasitics, including the per-terminal star legs on VINP/VINN/TAILP/"
    "OUTP1/OUTN1 and the net-to-net coupling capacitors among them"
)


def _noise_sub_model_lines() -> list[str]:
    """The loop-broken preamp sub-model, in the active DUT provenance.

    Schematic: built from the committed DUT fragment's OWN device lines
    (issue #24) -- tail, input pair, poly loads, absorber caps -- with
    everything past the preamp outputs omitted (the loop break; see the
    methodology note above). Sizing therefore tracks design/comparator.sch
    automatically; it is not transcribed here. The preamp contains no
    clocked device, so no CLK/CLKT steady-bias source is needed (the
    pre-DR-004 sub-model's Vclkfix/Vclkfixt lines existed to bias the
    omitted-from-latch tail's soft-clock gate; that device is no longer in
    the sub-model).

    Post-layout: the identical partition, but taken once at generation time
    by `layout/extract_pex.py` against the extracted netlist and committed,
    because on the extracted side "the preamp devices" is a connectivity
    question (a schematic device can be several drawn fingers, and each
    terminal hangs off a parasitic star leg) rather than a name lookup.
    """
    if _shared.dut_provenance() == "extracted":
        return [PEX_PREAMP_FRAGMENT.read_text()]
    return [
        _dut_device_line("XM_PTAIL"),
        _dut_device_line("XM_PINN"),
        _dut_device_line("XM_PINP"),
        _dut_device_line("XR_LP"),
        _dut_device_line("XR_LN"),
        _dut_device_line("XM_C1P"),
        _dut_device_line("XM_C1N"),
    ]


def _noise_deck(
    info: pdk.PdkInfo, corner: str, temp_c: float, *, drive: str = "balanced",
) -> str:
    if drive not in NOISE_DRIVES:
        raise ValueError(f"unknown AC noise drive {drive!r}; expected one of {NOISE_DRIVES}")
    note = VBIAS_NOTE_PEX if _shared.dut_provenance() == "extracted" else VBIAS_NOTE
    if drive == "balanced":
        stim_lines = [
            "Vdiff VDIFF 0 dc 0 AC 1",
            f"Vcm VCM_NODE 0 dc {VCM}",
            "Evinp VINP VCM_NODE VDIFF 0 0.5",
            "Evinn VINN VCM_NODE VDIFF 0 -0.5",
        ]
        ref_src = "Vdiff"
    else:
        stim_lines = [
            f"Vinp VINP 0 dc {VCM} AC 1",
            f"Vinn VINN 0 dc {VCM}",
        ]
        ref_src = "Vinp"
    lines = [
        *_deck_preamble(
            info, corner, temp_c,
            f"* comparator-decision input-referred noise ({note}; drive={drive}) "
            f"corner={corner} temp={temp_c}C supply={VDD}V (issues #9, #503)",
        ),
        *stim_lines,
        "",
        *_noise_sub_model_lines(),
        "",
        ".control",
        # sim/spiceinit sets 'option klu' repo-wide for corner-sweep speed,
        # but ngspice's KLU solver does not support .noise analysis. Switch
        # to SPARSE for this invocation only.
        "option sparse",
        "op",
        "print v(TAILP) v(OUTP1) v(OUTN1)",
        f"ac lin 1 {NOISE_FSTART_HZ:g} {NOISE_FSTART_HZ:g}",
        "let gain_at_fstart = mag(v(outp1)-v(outn1))",
        "print gain_at_fstart",
        f"noise v(outp1,outn1) {ref_src} dec 20 {NOISE_FSTART_HZ:g} {NOISE_FSTOP_HZ:g} 20",
        "print inoise_total onoise_total",
        ".endc",
        ".end",
    ]
    return "\n".join(lines) + "\n"


@dataclass
class NoiseResult:
    differential_rms_v: float
    op_tailp_v: float
    op_outp1_v: float
    op_outn1_v: float
    log_text: str
    corner: str
    temp_c: float
    onoise_rms_v: float = float("nan")
    drive: str = "balanced"
    gain_at_fstart: float | None = None


def run_noise(
    corner: str = "tt", temp_c: float = 27.0, quiet: bool = False,
    *, drive: str = "balanced",
) -> NoiseResult:
    info = pdk.resolve_or_raise()
    with tempfile.TemporaryDirectory(prefix="comparator-decision-noise-") as scratch:
        scratch_dir = Path(scratch)
        deck = _noise_deck(info, corner, temp_c, drive=drive)
        log_text = _shared._run(deck, scratch_dir, "noise")

    op_tailp = op_outp1 = op_outn1 = float("nan")
    gain_at_fstart = None
    differential = onoise = float("nan")
    for line in log_text.splitlines():
        s = line.strip()
        if s.startswith("v(tailp)"):
            op_tailp = float(s.split("=")[1])
        elif s.startswith("v(outp1)"):
            op_outp1 = float(s.split("=")[1])
        elif s.startswith("v(outn1)"):
            op_outn1 = float(s.split("=")[1])
        elif s.startswith("gain_at_fstart ="):
            gain_at_fstart = float(s.split("=")[1])
        elif s.startswith("inoise_total"):
            differential = float(s.split("=")[1])
        elif s.startswith("onoise_total"):
            onoise = float(s.split("=")[1])
    if not quiet:
        print(f"  op: TAILP={op_tailp:.4f}V OUTP1={op_outp1:.4f}V OUTN1={op_outn1:.4f}V")
        if gain_at_fstart is not None:
            print(f"  differential output gain at {NOISE_FSTART_HZ:g} Hz ({drive} drive) = {gain_at_fstart:.6f} V/V")
        print(f"  inoise_total (differential, {drive} drive) = {differential * 1000:.6f} mV rms")
        print(f"  onoise_total (differential output v(outp1,outn1)) = {onoise * 1000:.6f} mV rms")
    return NoiseResult(
        differential_rms_v=differential,
        op_tailp_v=op_tailp, op_outp1_v=op_outp1, op_outn1_v=op_outn1,
        log_text=log_text, corner=corner, temp_c=temp_c,
        onoise_rms_v=onoise, drive=drive, gain_at_fstart=gain_at_fstart,
    )


def write_noise_evidence(result: NoiseResult, note: str = "", supersedes: str = "") -> Path:
    info, record_id, netlist_sha, record_path, runs_dir = _begin_dut_record(
        "corners",
        netlist_text_fn=lambda info: _noise_deck(
            info, result.corner, result.temp_c, drive=result.drive,
        ),
    )
    evidence.write_new_text(runs_dir / "noise.log", result.log_text)

    clears_target, clears_stretch = grade_noise_bounds(result.differential_rms_v)
    diff_mv = result.differential_rms_v * 1000.0
    drive_desc = (
        "balanced differential drive (`Vdiff` AC 1 via noiseless +0.5/-0.5 VCVSes around VCM; "
        "`noise v(outp1,outn1) Vdiff`)"
        if result.drive == "balanced" else
        "single-ended input drive (`Vinp` AC 1, `Vinn` DC at VCM; `noise v(outp1,outn1) Vinp`)"
    )

    lines: list[str] = []
    a = lines.append
    lines += _record_header(
        record_id,
        provenance=(
            "- **Netlist provenance**: POST-LAYOUT / EXTRACTED, reduced "
            "sub-model -- the preamp partition of the extracted netlist "
            "(`layout/comparator.pex-preamp.spice`, from `layout/comparator.gds` "
            "via `klt extract --parasitics` and `layout/extract_pex.py`), extracted by "
            f"{_shared.extraction_versions(json.loads(_shared.PEX_ENVELOPE.read_text()))}, with "
            "its extracted lumped-RC parasitics; everything past the preamp "
            "outputs is the loop break; see Methodology for what that omits "
            "and for how the partition is taken."
        ) if _shared.dut_provenance() == "extracted" else (
            "- **Netlist provenance**: schematic-derived, reduced sub-model -- the "
            "DR-004 preamplifier stage's device lines (tail, input pair, poly "
            "loads, OUT1 absorber caps) are taken "
            "verbatim from `sim/comparator-decision/testbench/comparator_core.spice` "
            "(itself generated from `design/comparator.sch` by `./design/netlist.sh`); "
            "everything past the preamp outputs is the loop break; "
            "see Methodology for what that omits."
        ),
    )
    a(f"- **Corner matrix run**: process=['{result.corner}'], temperature_c=[{result.temp_c}], supply_v=[{VDD}] (1 point)")
    a(
        f"- **Noise methodology**: `ac-based`, integration bandwidth "
        f"{NOISE_FSTART_HZ:g}Hz-{NOISE_FSTOP_HZ:g}Hz, {drive_desc}. "
        f"ngspice sums all noisy devices in both preamp branches (and extracted "
        f"parasitics) into `onoise_total` at `v(outp1,outn1)` and refers that "
        f"total to the 1 V differential input reference, so `inoise_total` is "
        f"directly the differential input-referred noise rms with no extra "
        f"branch-doubling factor (issue #503). REDUCED SUB-MODEL, not "
        f"the full comparator_core.spice fragment: "
        f"{VBIAS_NOTE_PEX if _shared.dut_provenance() == 'extracted' else VBIAS_NOTE}. This is a "
        "named, flagged simplification (excludes the cross-coupled latch "
        "pair's own regenerative-phase noise contribution) -- a LOWER BOUND "
        "on the true regeneration-inclusive noise, per the port source's own "
        "documented derivation (see README.md)."
    )
    if note:
        a(f"- **Note**: {note}")
    a("- **Overall**: measured value recorded (informational plumbing proof, not pass/fail -- see Claim)")
    a("")
    a("## Measured value(s)")
    a("")
    a("| Quantity | Value | Corner condition |")
    a("|---|---|---|")
    a(f"| Op point: v(TAILP) | {result.op_tailp_v:.4f} V | {result.corner}/{result.temp_c}C/{VDD}V |")
    a(f"| Op point: v(OUTP1) | {result.op_outp1_v:.6f} V | {result.corner}/{result.temp_c}C/{VDD}V |")
    a(f"| Op point: v(OUTN1) | {result.op_outn1_v:.6f} V | {result.corner}/{result.temp_c}C/{VDD}V |")
    if result.gain_at_fstart is not None:
        a(f"| Differential output gain at {NOISE_FSTART_HZ:g} Hz | {result.gain_at_fstart:.6f} V/V | "
          f"{result.corner}/{result.temp_c}C/{VDD}V |")
    if result.onoise_rms_v == result.onoise_rms_v:
        a(
            f"| Differential output noise (`onoise_total` at `v(outp1,outn1)`) | "
            f"{result.onoise_rms_v * 1000:.6f} mV rms ({result.onoise_rms_v:.6e} V) | "
            f"{result.corner}/{result.temp_c}C/{VDD}V |"
        )
    a(
        f"| **Differential input-referred noise** (`inoise_total`, {result.drive} drive, "
        f"no extra branch-doubling factor) | **{diff_mv:.4f} mV rms** "
        f"(unrounded {diff_mv:.6f} mV / {result.differential_rms_v:.6e} V) | "
        f"{result.corner}/{result.temp_c}C/{VDD}V |"
    )
    a("")
    a(
        "- **Data provenance**: deterministic small-signal noise integration "
        "(sky130A BSIM4 device noise models, one ngspice `.noise` analysis at this PVT)"
    )
    a(
        f"- **Ratified bound comparison (DR-002)**: the Input-referred noise "
        f"row is RATIFIED at <= {NOISE_TARGET_MV:g} mV rms differential "
        f"(target) / <= {NOISE_STRETCH_MV:g} mV rms (stretch). Graded before "
        f"rounding ({diff_mv:.6f} mV rms differential, a LOWER BOUND, see Methodology), "
        f"this record "
        f"{'clears' if clears_target else 'DOES NOT clear'} "
        f"the target bound"
        + (
            f" and {'clears' if clears_stretch else 'DOES NOT yet clear'} "
            f"the stretch bound."
            if clears_target else
            " -- new information for the decision records to weigh, never "
            "silently superseding DR-002's disposition."
        )
    )
    a("")
    lines.extend(post_layout_delta_lines(
        "noise", result.corner, result.temp_c, result.differential_rms_v,
        unit_scale=1000.0))
    a("")
    return _finalize_record(
        lines, record_path, info, netlist_sha, "noise", supersedes=supersedes,
    )
