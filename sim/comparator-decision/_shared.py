"""Shared preamble for the `comparator-decision` experiment modules.

Everything the sibling experiment modules in this directory have in common:
the DUT-provenance switch (`--dut schematic` / `extracted`) and the fragment
parsing/re-tying that supports it, the fixed testbench constants, the
record-preamble prose and the committed schematic-level baselines, the ngspice
invocation seams, the evidence-record head/tail, and -- since issue #429 --
the resumable chunked-campaign store (`ResumableCampaign`) that `offset` and
`noise-tran` both subclass instead of carrying a private copy.

Read `run.py`'s module docstring first: it is this experiment's documentation,
and it explains why the experiment has a bespoke driver at all. Issue #224
moved this code out of that module unchanged, so every deck built on top of it
still emits byte-identical text.

`sim/comparator-decision/` is not a legal Python package name (the hyphen), so
`run.py` is loaded by path rather than imported, and its siblings reach each
other -- and `sim/harness/` -- through `sys.path`, exactly as `run.py` has
always reached the harness. This module performs that path setup for both
directories, and importing it is what makes `import regen` (etc.) work.

MONKEYPATCH SEAM: `_run` and `_run_many` are the only two functions in this
directory that invoke ngspice, and every caller reaches them as
`_shared._run(...)` / `_shared._run_many(...)` rather than through an imported
name. That is deliberate: it gives a test exactly one place to stub ngspice
out for every experiment at once.
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

EXPERIMENT_DIR = Path(__file__).resolve().parent
SIM_DIR = EXPERIMENT_DIR.parent
for _path in (str(SIM_DIR), str(EXPERIMENT_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness import evidence, pdk, toolchain  # noqa: E402


TESTBENCH_DIR = EXPERIMENT_DIR / "testbench"
DUT_FRAGMENT = TESTBENCH_DIR / "comparator_core.spice"

# --- DUT provenance: schematic-level vs. post-layout (issue #57, T1 item 7).
#
# Both fragments are FLAT device-level SPICE that inlines at the same place in
# every deck the sibling experiment modules build, expose the same node names (CLK/VDD/GND/VINP/VINN/OUTP/
# OUTN plus the internal TAILP/OUTP1/OUTN1/TAIL2/CLKT), and are selected by
# `--dut`. See layout/extract_pex.py for the derivation and resistor re-draw
# history. Stored schematic runs can use a different PDK or simulator.
REPO_ROOT = EXPERIMENT_DIR.parent.parent
LAYOUT_DIR = REPO_ROOT / "layout"
PEX_FRAGMENT = LAYOUT_DIR / "comparator.pex.spice"
PEX_PREAMP_FRAGMENT = LAYOUT_DIR / "comparator.pex-preamp.spice"
PEX_LATCH_FRAGMENT = LAYOUT_DIR / "comparator.pex-latch.spice"
PEX_ENVELOPE = LAYOUT_DIR / "extract-parasitics.json"

DUT_PROVENANCES = ("schematic", "extracted")
# Module-level rather than threaded through ~15 deck builders and their
# callers: provenance is a property of the whole run, set once by main() (or
# by set_dut_provenance() from a test), never varied mid-run.
_DUT_PROVENANCE = "schematic"


def set_dut_provenance(which: str) -> None:
    global _DUT_PROVENANCE
    if which not in DUT_PROVENANCES:
        raise ValueError(f"unknown DUT provenance {which!r}")
    if which == "extracted":
        missing = [
            p for p in (PEX_FRAGMENT, PEX_PREAMP_FRAGMENT, PEX_LATCH_FRAGMENT)
            if not p.exists()
        ]
        if missing:
            raise SystemExit(
                "post-layout DUT requested but "
                + ", ".join(str(p.relative_to(REPO_ROOT)) for p in missing)
                + " is missing -- run `python3 layout/extract_pex.py` first"
            )
    _DUT_PROVENANCE = which


def dut_provenance() -> str:
    return _DUT_PROVENANCE


def _dut_fragment() -> Path:
    return PEX_FRAGMENT if _DUT_PROVENANCE == "extracted" else DUT_FRAGMENT


# --- POST-LAYOUT DECK SURGERY: moving a terminal of the extracted DUT
# (issue #65; issue #57 refused to guess these three rules, this is the
# answer it deferred).
#
# `reset` and `noise-tran` do not simulate the DUT fragment as committed:
# each builds a deck in which ONE terminal of the latch steering pair is
# attached somewhere else. On the schematic fragment that is a text edit with
# no ambiguity in it -- the terminal names the node. On the extracted
# fragment it is three separate questions, and all three are answered here,
# next to the code that implements them, rather than in a commit message.
#
#   RULE 1 -- WHICH DEVICE, when the layout drew one schematic device as
#   several. `layout/extract_pex.py` names the parallel fingers of a split
#   schematic device `NAME__a`, `NAME__b`, ... (each W=13 input-pair device
#   is two W=6.5 fingers, which is why the extraction reports 18 devices
#   against the schematic's 16). CONVENTION: naming a schematic device in a
#   transformation names EVERY drawn instance of it, and they are transformed
#   together -- they are one device that happens to be drawn in pieces, and
#   splitting them would build a circuit the schematic counterfactual does
#   not describe. `_instance_names()` implements it and refuses a name
#   that resolves to nothing. On the committed layout neither sub-command
#   exercises the convention: the steering pair (W=8) is drawn unsplit, and
#   the split devices are the input pair, which neither sub-command moves.
#   That is a fact about this layout, not a property of the rule, so it is
#   asserted by a test rather than assumed.
#
#   RULE 2 -- WHERE TO CUT, when no terminal sits on the node. The extractor
#   gives every device terminal its own star leg node (`TAIL2__t2`) tied to
#   the net's hub (`TAIL2`) through that terminal's share of the net's series
#   resistance (`R_TAIL2__t2_TAIL2`). Nothing is attached to the logical node
#   directly. CONVENTION: THE STAR LEG TRAVELS WITH THE TERMINAL. Moving a
#   terminal to a new net re-points that leg resistor's HUB end at the new
#   net (and renames it to match); the device line itself is never edited.
#   Consequences, stated because they are the reason for the choice: the leg
#   is not stranded on a one-connection node, no extracted resistance is
#   deleted, and none is re-attributed to a net it was not extracted for --
#   the leg keeps its own value and its own terminal, it just terminates
#   elsewhere. The two alternatives both lose information: moving the device
#   terminal to the new net and dropping the leg silently deletes that
#   terminal's extracted resistance, and moving it while leaving the leg
#   behind strands the leg. What the rule does NOT claim is that this is the
#   resistance the re-routed layout would have had -- it is a
#   netlist-level counterfactual, exactly as the schematic-level one is.
#
#   RULE 3 -- WHICH SIDE OF THE LEG a series source is inserted on. This one
#   has a determinate answer rather than a preference. A star-leg node has
#   exactly TWO connections -- its own device terminal and its own leg
#   resistor -- so the leg resistor and an inserted ideal (zero-impedance)
#   voltage source are two two-terminal elements in series, and series
#   elements commute: inserting the source between the device terminal and
#   its leg gives the electrically IDENTICAL network to inserting it between
#   the leg's far end and the hub. `_star_leg_resistor()` asserts the
#   two-connection premise rather than assuming it, so the equivalence is
#   checked on the fragment actually being simulated. Given the freedom, the
#   deck inserts on the HUB side (leg re-pointed to the injected node, source
#   from the injected node to the hub) because that is the same single
#   mechanism RULE 2 already uses, and it makes the deck's source line
#   (`Vstp GST_P OUTP1`) textually identical to the schematic deck's.


def _parse_devices(text: str) -> dict[str, list[str]]:
    """{instance name: [token, ...]} for one flat SPICE fragment.

    Continuation lines ('+ ...') are folded into the instance they continue,
    and comment/blank lines are dropped -- so the result is one flat token
    list per device instance, in file order.
    """
    devices: dict[str, list[str]] = {}
    current: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("*"):
            continue
        if line.startswith("+"):
            if current is not None:
                devices[current].extend(line[1:].split())
            continue
        tokens = line.split()
        current = tokens[0]
        devices[current] = tokens[1:]
    return devices


def _instance_names(devices: dict[str, list[str]], base: str) -> list[str]:
    """RULE 1: every drawn instance of the schematic device `base`."""
    if base in devices:
        return [base]
    fingers = sorted(n for n in devices if n.startswith(f"{base}__"))
    if not fingers:
        raise KeyError(
            f"no instance named {base!r} in this DUT fragment, and no "
            f"{base}__<finger> split of it either"
        )
    return fingers


def _star_leg_hub(token: str) -> str | None:
    """The hub net of an extractor star-leg node, or None for a bare net."""
    base, sep, leg = token.partition("__t")
    return base if sep and leg.isdigit() else None


def _star_leg_resistor(devices: dict[str, list[str]], leg_node: str) -> tuple[str, str]:
    """(resistor name, value) of the star leg tying `leg_node` to its hub.

    Asserts RULE 3's premise: the leg node is PRIVATE to exactly one device
    terminal and exactly one star resistor. If a future extraction ever
    attached something else there, series-commutation would stop holding and
    "which side of the leg" would become a real choice again -- so this
    fails loudly instead of quietly changing what the deck measures.
    """
    hub = _star_leg_hub(leg_node)
    users = [
        name for name, tokens in devices.items()
        if leg_node in [t for t in tokens if "=" not in t]
    ]
    resistors = [
        n for n in users
        if n.startswith("R_") and devices[n][:2] == [leg_node, hub]
    ]
    if len(users) != 2 or len(resistors) != 1:
        raise RuntimeError(
            f"star-leg node {leg_node!r} is attached to {len(users)} elements "
            f"({', '.join(sorted(users))}) with {len(resistors)} star "
            "resistor(s) to its hub; this deck's terminal-move rules assume "
            "exactly one device terminal plus one star resistor there (see "
            "the POST-LAYOUT DECK SURGERY note in this file)"
        )
    return resistors[0], devices[resistors[0]][2]


def _retie_star_legs(text: str, moves: list[tuple[str, int, str]]) -> str:
    """RULE 2 applied to an extracted fragment.

    `moves` is a list of (schematic device name, terminal index, new net).
    Returns the fragment text with each named terminal's star-leg resistor
    re-pointed from its own hub to `new net`, every other line byte-identical
    to the input. Terminal indices are the SPICE order d/g/s/b.
    """
    devices = _parse_devices(text)
    plan: dict[str, str] = {}
    for base, terminal, new_net in moves:
        for inst in _instance_names(devices, base):
            leg_node = devices[inst][terminal]
            if _star_leg_hub(leg_node) is None:
                raise RuntimeError(
                    f"{inst} terminal {terminal} is on bare net "
                    f"{leg_node!r}, not on a parasitic star leg -- this "
                    "fragment is not an extracted one"
                )
            name, _value = _star_leg_resistor(devices, leg_node)
            plan[name] = new_net
    out: list[str] = []
    retied: set[str] = set()
    for raw in text.splitlines():
        tokens = raw.split()
        if len(tokens) == 4 and tokens[0] in plan:
            leg_node, new_net, value = tokens[1], plan[tokens[0]], tokens[3]
            out.append(f"R_{leg_node}_{new_net} {leg_node} {new_net} {value}")
            retied.add(tokens[0])
        else:
            out.append(raw)
    if retied != set(plan):
        raise RuntimeError(
            "failed to re-point star legs "
            + ", ".join(sorted(set(plan) - retied))
        )
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


# The two terminal moves this driver makes, as (schematic device, terminal
# index, replacement). Named once so the reset counterfactual, the noise-tran
# injection and their tests all refer to the same definition.
TERMINAL_GATE, TERMINAL_SOURCE = 1, 2
RESET_GND_TIE_MOVES = [
    ("XM_STN_P", TERMINAL_SOURCE, "GND"),
    ("XM_STN_N", TERMINAL_SOURCE, "GND"),
]
STEERING_GATE_INJECTION = (
    # (schematic device, injected node, its drain node, its gate net)
    ("XM_STN_P", "GST_P", "OUTP", "OUTP1"),
    ("XM_STN_N", "GST_N", "OUTN", "OUTN1"),
)

# --- Fixed testbench constants. This repo's target-spec table (top-level
# README) is ratified per-row -- DR-002 (Offset sigma, Input-referred
# noise, Kickback) and DR-005 (Decision time); only Supply/power is
# DRAFT/OPEN with no ratified bound -- so the spec-row constants below
# carry the DR-002/DR-005 ratified bounds, matching the constants
# sky130-sar-adc's comparator-decision driver used at the same DUT nodes. ---
VDD = 1.8  # V -- this repo's own 1.8V core-supply constraint (CLAUDE.md).
VCM = VDD / 2  # 0.9V common-mode input.
RESET_NS = 5.0  # reset (CLK=0) duration before the single evaluate edge.
RESET_TR_NS = 0.1  # clock edge rise/fall time.
DECIDE_THRESHOLD_V = 0.5 * VDD  # |v(outp)-v(outn)| crossing this = "decided"
PICKOFF_NS = 0.65
# 0.3 ns until DR-003 (issue #30), 1.0 ns until DR-004 (issue #34). The
# pick-off point is a METHODOLOGY constant: it must land in the linear,
# mid-separation window of |OUTP-OUTN|, wherever the design's evaluate
# onset puts that window. The pre-DR-003 design's ~100 ps onset put it at
# 0.3 ns (gain 5.8156 V/V, record 20260916-003531-52eb9b2). The DR-003
# soft-clock shaper stretched the onset and 0.3 ns fell into the shaped
# dead zone (the superseded record 20260921-192020-bb32850 measured onset
# latency dispersion, not offset); 1.0 ns re-anchored it for the DR-003
# design (ideal-device gains 0.8 -> 9.4, 1.0 -> 13.2 V/V). The DR-004
# preamp makes the whole decision so much faster that at 1.0 ns every
# calibration input is rail-saturated (1 mV -> 0.74 V, 10 mV -> 1.48 V,
# gain fit garbage), so it re-anchors again to 0.65 ns -- measured
# calibration line: 1 mV -> 68.1 mV, 2 -> 135.5, 5 -> 329.5, 10 -> 639.3
# (6% top-to-bottom compression, mid-separation window, and past the
# shaper's onset the DR-003 incident established must be cleared). The
# record's own Methodology line prints this constant, so every record
# states which pick-off point produced it.
# The DR-002-ratified Offset row's bounds -- recorded here so the record
# states its own comparison against the ratified row (values cite DR-002
# Decision 1: target <= 15 mV 3-sigma, stretch <= 8 mV 3-sigma, input-referred).
OFFSET_TARGET_MV = 15.0
OFFSET_STRETCH_MV = 8.0
NOISE_FSTART_HZ = 1e3
NOISE_FSTOP_HZ = 1e9

PROCESS_CORNERS = ["tt", "ss", "ff", "sf", "fs"]

# --- Shared evidence-record preamble fields. Since issue #24 the DUT is this
# repo's OWN design (design/comparator.sch), not the sky130-sar-adc-ported
# placeholder issue #9 stood up the plumbing against -- and CLAIM_TEXT below
# states that plus the target-spec table's per-row ratification status
# (DR-002/DR-005 ratified; only Supply/power DRAFT/OPEN). Both halves of that
# have to be said, and said the same way in every record this driver writes. ---
CLAIM_TEXT = (
    "- **Claim**: None by itself -- top-level README target-spec rows are "
    "graded by their ratifying decision record, and per DR-002 (2026-09-16, "
    "merged) the Offset sigma, Input-referred noise, and Kickback rows are "
    "RATIFIED while per DR-005 (2026-09-22, this campaign's record) Decision "
    "time vs. overdrive is RATIFIED and only Supply/power stays DRAFT/OPEN. "
    "What this record characterizes is **this repo's own "
    "comparator**: `design/comparator.sch`, the DR-004 static-preamplifier + "
    "StrongARM-latch topology (superseding DR-001's no-preamp scoping) with "
    "the DR-003 soft-clock shaper still on the clock port, at a sizing "
    "derived from this PDK's own mismatch models (see the schematic's "
    "sizing-rationale block, DR-001 Amendment 1, DR-003, DR-004, and "
    "DR-005). Any statement about a ratified row's compliance made below "
    "cites the bound and the number side by side."
)
SCHEMATIC_NETLIST_PROVENANCE = (
    "- **Netlist provenance**: schematic-derived "
    "(`design/comparator.sch` -> `./design/netlist.sh` -> "
    "`sim/comparator-decision/testbench/comparator_core.spice`)"
)


def extraction_versions(report: dict) -> str:
    provenance = report["provenance"]
    return f"klt {provenance['klt_version']} on klayout {provenance['klayout_version']}"


def extracted_netlist_provenance() -> str:
    """The POST-LAYOUT provenance line, with its RC summary and TOOL PIN read
    out of the committed `layout/extract-parasitics.json` rather than
    transcribed.

    Derived, not hardcoded, because both halves are re-generated evidence.
    The RC totals change whenever the layout or the extractor does, and PR
    #67's review found the harder case: klt/klayout builds that agree on
    every capacitance to the last digit but differ by up to 2.3x per net on
    RESISTANCE (17.52 kohm vs 14.70 kohm in total on this block). A
    transcribed figure silently describes the wrong extraction after a
    re-run; a derived one cannot. Each record therefore states the exact
    extraction build its numbers came from.
    """
    report = json.loads(PEX_ENVELOPE.read_text())
    par = report["parasitics"]
    return (
        "- **Netlist provenance**: POST-LAYOUT / EXTRACTED "
        "(`layout/comparator.gds` -> `klt extract --parasitics` -> "
        "`layout/comparator.extract.spice` -> `layout/extract_pex.py` -> "
        f"`layout/comparator.pex.spice`), extracted by {extraction_versions(report)} -- the "
        "pin `docs/environment-setup.md` records and CI installs, asserted "
        "by `layout/extract_pex.py` because extracted resistances are not "
        f"stable across builds. Lumped-RC parasitics: {par['r_count']} star "
        f"resistors, {par['c_count']} net-to-ground capacitors and "
        f"{par['cc_count']} net-to-net coupling capacitors, "
        f"{par['total_capacitance_ff']:.2f} fF total ground capacitance and "
        f"{par['total_resistance_ohm'] / 1000.0:.2f} kohm total series "
        f"resistance over {report['net_count']} nets "
        "(`layout/extract-parasitics.json`). The per-net series R is the "
        "extractor's DEFAULT single-lumped-star model, which is coarse on "
        "the supply nets specifically (GND and VDD carry the bulk of it) "
        "and is expected to be pessimistic there -- see "
        "`sim/comparator-decision/README.md`. "
        "Net names are the SCHEMATIC names, carried across by the 12/12 net "
        "correspondence in the committed `layout/lvs-report.json`, so every "
        "probe in this deck names the same circuit node the schematic-level "
        "record's probe named. The #123 re-draw used 0.35 um `res_high_po` "
        "resistors. The XR_ instance parameters in the snapshot preserve "
        "the extracted widths."
    )


def netlist_provenance() -> str:
    return (
        extracted_netlist_provenance() if _DUT_PROVENANCE == "extracted"
        else SCHEMATIC_NETLIST_PROVENANCE
    )


def _record_header(
    record_id: str, *,
    heading: str = "Record",
    provenance: str | None = None,
) -> list[str]:
    """The five lines every record opens with (issue #237): the `#` heading,
    a blank line, the Record ID bullet, the claim line, and the netlist
    provenance bullet.

    `heading` is the words between `#` and the record id, so the Monte
    Carlo record's `# Monte Carlo record ...` heading is that parameter
    rather than a silent divergence from the default. `provenance`, when
    given, replaces `netlist_provenance()` -- `noise`'s reduced-sub-model
    record describes a differently-derived netlist and inlines its own
    bullet, and that is this parameter too, so the remaining callers share
    one provenance line by construction."""
    return [
        f"# {heading} {record_id}",
        "",
        f"- **Record ID**: {record_id}",
        CLAIM_TEXT,
        provenance if provenance is not None else netlist_provenance(),
    ]


# --- Schematic-level anchors the post-layout re-runs are differenced against
# (issue #57 acceptance criteria: "each post-layout record documents its
# schematic-level counterpart record path AND the numeric delta -- not just
# the new number in isolation"). Every entry names a COMMITTED record under
# records/ measured by the same sub-command at the same corner and temperature.
# The PDK, simulator and sample counts can differ. Values are transcribed
# from the named records. ---
@dataclass(frozen=True)
class Baseline:
    record_id: str
    quantity: str
    value: float
    unit: str
    conditions: str
    historical_injection: bool = False


# The seven PVT points DR-005 grades the ratified rows across, in one place so
# a coverage claim can be checked against a list rather than against prose.
# `offset` grades the `_mm` mismatch variant of each process corner (and the
# committed schematic-level `_mm` campaign ran them all at 27 C), so this
# tuple is the temperature axis for the non-Monte-Carlo sub-commands.
GRADED_CORNERS: tuple[tuple[str, float], ...] = (
    ("tt", 27.0),
    ("ss", -40.0),
    ("ff", 125.0),
    ("sf", -40.0),
    ("sf", 125.0),
    ("fs", -40.0),
    ("fs", 125.0),
)

# `offset`'s own graded axis, which is NOT GRADED_CORNERS. The sub-command
# grades the `_mm` mismatch variant of each process corner, and every
# committed offset record in this repo -- schematic-level and post-layout
# alike -- holds temperature at 27 C so the five figures differ only in
# process. So the coverage question for this row is "all five `_mm` corners
# at 27 C", not "all seven (corner, temperature) points". Named once here so
# a coverage claim is checkable against a list (issue #80).
OFFSET_GRADED_CORNERS: tuple[tuple[str, float], ...] = tuple(
    (corner, 27.0) for corner in PROCESS_CORNERS
)


SCHEMATIC_BASELINES: dict[tuple[str, str, float], Baseline] = {
    ("regen", "tt", 27.0): Baseline(
        "20261121-033724-4d73da9", "regeneration time at 50 mV overdrive",
        0.4025, "ns", "8/8 sweep points resolved",
    ),
    ("regen", "ss", -40.0): Baseline(
        "20261121-033832-4d73da9", "regeneration time at 50 mV overdrive",
        0.3575, "ns", "7/8 sweep points resolved (0.5 mV does not resolve)",
    ),
    # The remaining five graded `regen` corners (DR-005's full-corner campaign,
    # issue #41). Added by issue #64, which extends the post-layout campaign off
    # the two anchors #57 measured; every value is transcribed from the named
    # committed record's own 50 mV sweep row.
    ("regen", "ff", 125.0): Baseline(
        "20261121-033850-4d73da9", "regeneration time at 50 mV overdrive",
        0.4975, "ns", "8/8 sweep points resolved",
    ),
    ("regen", "sf", -40.0): Baseline(
        "20261121-033907-4d73da9", "regeneration time at 50 mV overdrive",
        0.3475, "ns", "8/8 sweep points resolved",
    ),
    ("regen", "sf", 125.0): Baseline(
        "20261121-033940-4d73da9", "regeneration time at 50 mV overdrive",
        0.4725, "ns", "8/8 sweep points resolved",
    ),
    ("regen", "fs", -40.0): Baseline(
        "20261121-033955-4d73da9", "regeneration time at 50 mV overdrive",
        0.3725, "ns", "8/8 sweep points resolved",
    ),
    ("regen", "fs", 125.0): Baseline(
        "20261121-034048-4d73da9", "regeneration time at 50 mV overdrive",
        0.5375, "ns", "8/8 sweep points resolved",
    ),
    ("offset-bisect", "tt", 27.0): Baseline(
        "20261121-080004-4d73da9", "decision-flip vindiff (input-referred systematic offset)",
        0.0391, "mV", "18 probes, tolerance 0.1 mV; the symmetric fragment's "
        "flip sits at ~0 by construction (negative control, issue #66)",
    ),
    # The ss/-40C schematic counterpart has NO single flip: a symmetric
    # +/-0.8203 mV NON-DECISION band (neither sign crosses within the
    # 200 ns bisection window) is that corner's intrinsic resolvable-
    # overdrive floor, centered on 0 by symmetry. The baseline value is
    # the band midpoint; the extracted counterpart's delta against it is
    # the layout's systematic SHIFT of the usable-decision region, and its
    # own record states its band edges (record 20261121-080454-4d73da9,
    # issue #66).
    ("offset-bisect", "ss", -40.0): Baseline(
        "20261121-080454-4d73da9",
        "decision-boundary midpoint (schematic: symmetric +/-0.8203 mV non-decision band)",
        0.0, "mV", "wrong-polarity edge -0.8203, resolved edge +0.8203 mV; "
        "18 probes, tolerance 0.1 mV",
    ),
    ("kickback", "tt", 27.0): Baseline(
        "20261120-224448-059ee87", "peak `loaded` input-node disturbance",
        1.8902, "mV", "1 kohm source impedance, 50 mV overdrive, "
        "`ideal` control 0.0000 mV",
    ),
    # The remaining six graded `kickback` corners: `ss`/-40C and `ff`/125C from
    # DR-004 (issue #34), the four `sf`/`fs` skews from DR-005 (issue #41).
    # Added by issue #64. `sf`/-40C is the schematic-level worst case and the
    # only pre-layout stretch-figure breach, which is why #64 runs it first.
    ("kickback", "ss", -40.0): Baseline(
        "20261121-034500-4d73da9", "peak `loaded` input-node disturbance",
        1.8605, "mV", "1 kohm source impedance, 50 mV overdrive, "
        "`ideal` control 0.0000 mV",
    ),
    ("kickback", "ff", 125.0): Baseline(
        "20261121-033648-4d73da9", "peak `loaded` input-node disturbance",
        1.7677, "mV", "1 kohm source impedance, 50 mV overdrive, "
        "`ideal` control 0.0000 mV",
    ),
    ("kickback", "sf", -40.0): Baseline(
        "20261121-034032-4d73da9", "peak `loaded` input-node disturbance",
        2.0208, "mV", "1 kohm source impedance, 50 mV overdrive, "
        "`ideal` control 0.0000 mV; the only schematic-level corner over the "
        "<= 2 mV stretch figure (by 1%)",
    ),
    ("kickback", "sf", 125.0): Baseline(
        "20261121-034028-4d73da9", "peak `loaded` input-node disturbance",
        1.7837, "mV", "1 kohm source impedance, 50 mV overdrive, "
        "`ideal` control 0.0000 mV",
    ),
    ("kickback", "fs", -40.0): Baseline(
        "20261121-034044-4d73da9", "peak `loaded` input-node disturbance",
        1.8408, "mV", "1 kohm source impedance, 50 mV overdrive, "
        "`ideal` control 0.0000 mV",
    ),
    ("kickback", "fs", 125.0): Baseline(
        "20261121-034103-4d73da9", "peak `loaded` input-node disturbance",
        1.6091, "mV", "1 kohm source impedance, 50 mV overdrive, "
        "`ideal` control 0.0000 mV",
    ),
    ("offset", "tt", 27.0): Baseline(
        "20261121-073855-4d73da9", "input-referred offset stdev",
        2.3027, "mV", "N=16 draws at `tt_mm`, seed 1, pick-off 0.65 ns, "
        "same-seed negative control stdev exactly 0",
    ),
    # The other four `_mm` mismatch corners of the DR-005 schematic-level
    # campaign (issue #41), all at 27 C -- `offset` grades the mismatch
    # variant of each process corner at the ONE temperature every committed
    # offset record in this repo uses, so its corner axis is the five `_mm`
    # corners rather than the seven (corner, temperature) points
    # GRADED_CORNERS lists. Added by issue #80, which runs the post-layout
    # counterparts #64 deliberately skipped; without these anchors each of
    # those runs would fall back to `post_layout_delta_lines()`'s
    # "no committed counterpart" note and record a bare number.
    ("offset", "ss", 27.0): Baseline(
        "20261121-074337-4d73da9", "input-referred offset stdev",
        2.3962, "mV", "N=16 draws at `ss_mm`, seed 1, pick-off 0.65 ns, "
        "same-seed negative control stdev exactly 0; the nominally binding "
        "schematic-level corner",
    ),
    ("offset", "ff", 27.0): Baseline(
        "20261121-074654-4d73da9", "input-referred offset stdev",
        2.0463, "mV", "N=16 draws at `ff_mm`, seed 1, pick-off 0.65 ns, "
        "same-seed negative control stdev exactly 0",
    ),
    ("offset", "sf", 27.0): Baseline(
        "20261121-075012-4d73da9", "input-referred offset stdev",
        2.1357, "mV", "N=16 draws at `sf_mm`, seed 1, pick-off 0.65 ns, "
        "same-seed negative control stdev exactly 0",
    ),
    ("offset", "fs", 27.0): Baseline(
        "20261121-075327-4d73da9", "input-referred offset stdev",
        2.3863, "mV", "N=16 draws at `fs_mm`, seed 1, pick-off 0.65 ns, "
        "same-seed negative control stdev exactly 0",
    ),
    ("noise", "tt", 27.0): Baseline(
        "20261203-220113-c90b25da", "differential input-referred noise",
        0.4034, "mV rms", "loop-broken AC sub-model of the DR-004 preamp, "
        "balanced +1/2/-1/2 differential drive, 1 kHz-1 GHz (issue #503)",
    ),
    ("noise-tran", "tt", 27.0): Baseline(
        "20261121-091933-4d73da9",
        "decision-referred input-referred noise sigma (pick-off MC)",
        0.1457, "mV", "N=128 pick-off seeds, central 90% bootstrap interval [0.1322, 0.1585] mV, "
        "gain 64.4571 V/V, decision-transition cross-check 0.1401 mV "
        "(64 seeds/sign/point)",
        historical_injection=True,
    ),
    # The two graded `noise-tran` corners beyond tt/27C that the issue #41
    # schematic-level campaign measured: `ss`/-40C and `ff`/125C, the
    # slow/cold and fast/hot anchors. Added by issue #89. Without these
    # entries a post-layout run at either corner printed
    # `post_layout_delta_lines()`'s "no committed schematic-level record
    # exists" note -- honest in form but FALSE in fact, since a committed
    # counterpart sat in `records/` the whole time. The four remaining graded
    # points (`sf`/-40C, `sf`/125C, `fs`/-40C, `fs`/125C) genuinely have no
    # schematic-level `noise-tran` counterpart, so they correctly keep
    # falling through to that note.
    ("noise-tran", "ss", -40.0): Baseline(
        "20261121-094511-4d73da9",
        "decision-referred input-referred noise sigma (pick-off MC)",
        0.1292, "mV", "N=128 pick-off seeds, central 90% bootstrap interval [0.1144, 0.1416] mV, "
        "gain 77.6506 V/V, 64 seeds/sign/point. The decision-transition "
        "cross-check is NOT MEASURABLE at this corner (every pair degenerate -- the "
        "sigma-scaled overdrives sit below this corner's "
        "resolvable-overdrive floor), so the pick-off statistic stands "
        "alone",
        historical_injection=True,
    ),
    ("noise-tran", "ff", 125.0): Baseline(
        "20261121-100659-4d73da9",
        "decision-referred input-referred noise sigma (pick-off MC)",
        0.1554, "mV", "N=128 pick-off seeds, central 90% bootstrap interval [0.1410, 0.1688] mV, "
        "gain 38.1254 V/V, decision-transition cross-check 0.1693 mV "
        "(64 seeds/sign/point)",
        historical_injection=True,
    ),
}

# `reset` has no scalar to difference -- it is a four-criterion pass/fail
# screen with a paired positive control -- so its post-layout record names
# its schematic-level counterpart here and compares VERDICTS plus the two
# supply-current columns, rather than going through
# `post_layout_delta_lines()` (issue #65).
RESET_SCHEMATIC_COUNTERPART = "20261121-033635-4d73da9"


def baseline_for(mode: str, corner: str, temp_c: float) -> Baseline | None:
    return SCHEMATIC_BASELINES.get((mode, corner, float(temp_c)))


def kickback_subset_justification(corner: str, temp_c: float) -> str:
    """Why a `kickback` record is allowed to run one PVT point.

    Issue #30 minted this justification when tt/27C was the ONLY corner the
    Kickback row had been measured at, and hardcoded its tt/27C wording. Issue
    #41 (schematic-level) and #64 (post-layout) then ran the other six graded
    corners, at which point that fixed text became a false statement printed
    into a record whose own `Corner matrix run` line said `sf`/-40C. Derive it
    from the corner actually run instead, so a record can never claim to have
    measured a point it did not.
    """
    if (corner, float(temp_c)) == ("tt", 27.0):
        return (
            "this record re-measures the SAME single nominal corner "
            "(tt/27C, 1 kOhm, 50 mV overdrive) issue #26's kickback record "
            "(20260916-060139-f1eb978, the pre-mitigation measurement "
            "DR-002's Kickback disposition cites) used, so the before/after "
            "comparison DR-002 asked for is direct and like-for-like per "
            "issue #30's acceptance criteria"
        )
    return (
        f"one corner per record, by design -- this record measures "
        f"{corner}/{temp_c:g}C, one of the seven PVT points DR-005 grades the "
        "ratified rows across. The Kickback row's full graded corner set is "
        "assembled from one such record per corner rather than from a single "
        "multi-corner record, so each corner keeps its own independently "
        "citable evidence and its own delta against the schematic-level "
        "counterpart at the SAME corner. See the corner-coverage table in "
        "`sim/comparator-decision/README.md` for which corners are measured "
        "at which DUT provenance"
    )


def subset_corner_campaign_reason() -> str:
    """Why an `offset`/`regen` record runs one PVT point rather than the
    full ratified PVT corner sweep or Monte Carlo campaign.

    offset.py and regen.py used to carry byte-identical copies of this
    justification, and both asserted the campaign was waiting on the
    target-spec table's ratification -- a clause the table's own state
    refuted: four of its five rows are RATIFIED (DR-002, DR-005) and these
    drivers grade against the ratified constants. The clause was written
    into the `Corner matrix run` field of every record emitted, so each
    new record re-published the claim #246 / PR #258 retired (issue #284;
    that pass swept the string "target-spec table is DRAFT", which shares
    no substring with this wording, which is how both copies survived it).
    One helper instead of two copies, so the next wording change cannot
    leave a straggler behind.

    Issue #486: the #284 restatement then went stale the same way, because
    it asserted project-status facts -- that the Supply/power row had
    never been measured (false since the #134 schematic campaign), that T1
    sign-off item 5 could not be graded pending #188 (false once #188
    closed and `manifests/t1-signoff-report.json` graded it), and whether
    aggregate full-corner verification across the repository had finished
    (a project-wide conclusion a single run cannot establish). A record is
    append-only evidence, so every unguarded status fact baked into it is
    a fact the tree will eventually contradict. What this text keeps is
    what this run itself covered plus the guarded ratification state that
    `TestRatificationProseMatchesReadmeTable` cross-checks against the
    README table; for aggregate measurements and full-corner verification
    it points at the two live reports without restating their conclusions.
    """
    return (
        "**subset-corner justification**: single-point characterization of "
        "this repo's own design at the stated corner, per issue #24's "
        "acceptance criteria; this run covers only that single PVT point, "
        "not a full ratified PVT corner sweep or Monte Carlo campaign: "
        "four of the target-spec table's five rows are RATIFIED (DR-002: "
        "Offset sigma, Input-referred noise, Kickback; DR-005: Decision "
        "time vs. overdrive) and these drivers grade against those "
        "ratified constants, excluding Supply/power coverage (the one "
        "DRAFT/OPEN row -- no ratified bound; the energy-per-decision "
        "measurements are in `sim/characterization-report.md`). See "
        "`manifests/t1-signoff-report.json`, T1 sign-off item 5 (full "
        "corner verification vs a ratified spec), for full-corner "
        "verification"
    )


def simulation_versions(info: pdk.PdkInfo) -> tuple[str, str]:
    return _resolve_pdk_line(info), toolchain._ngspice_version() or "unknown"


def schematic_comparison(record_id: str, extracted_versions: tuple[str, str]) -> str:
    record = (EXPERIMENT_DIR / "records" / f"{record_id}.md").read_text()
    fields = dict(line[2:].split(": ", 1) for line in record.splitlines()
                  if line.startswith(("- PDK: ", "- ngspice: ")))
    schematic = fields["PDK"], fields["ngspice"]
    if schematic == extracted_versions:
        return (f"- **Comparison conditions**: Both DUTs used {schematic[0]} "
                f"and {schematic[1]}.")
    pdk_line, ngspice_line = extracted_versions
    return ("- **Historical schematic comparison**: The schematic run used "
            f"{schematic[0]} and {schematic[1]}. The extracted run used "
            f"{pdk_line} and {ngspice_line}. The delta includes the change "
            "of DUT and any effect of the different simulation environments.")


def post_layout_delta_lines(
    mode: str, corner: str, temp_c: float, measured: float, unit_scale: float = 1.0,
) -> list[str]:
    """The "## Post-layout delta" section every `--dut extracted` record
    carries. Returns [] on a schematic-provenance run, and an explicit
    "no committed counterpart" note when the anchor is missing -- a
    post-layout number with nothing to difference it against is still worth
    recording, but must not look like it was compared when it was not."""
    if _DUT_PROVENANCE != "extracted":
        return []
    out = ["", "## Post-layout delta vs. the schematic-level record", ""]
    base = baseline_for(mode, corner, temp_c)
    if base is None:
        if mode == "noise" and (corner, temp_c) in GRADED_CORNERS:
            out.append(
                f"No standalone schematic AC record at {corner}/{temp_c}C. "
                "The KLT schematic measurement for this PVT is in "
                "`sim/comparator-decision/klt-t1/report-noise.json`."
            )
            return out
        out.append(
            f"No committed schematic-level `{mode}` record exists at "
            f"{corner}/{temp_c}C to difference this figure against, so this "
            "record states the post-layout number alone. It is not a delta."
        )
        return out
    if base.historical_injection:
        out.append(
            f"Historical schematic counterpart: `sim/comparator-decision/records/{base.record_id}.md` "
            f"({base.value:.4f} {base.unit}, {base.conditions}). Its per-side injection used "
            "the full differential RMS. A layout comparison requires a schematic run "
            "with the reconciled per-side calibration (diff/sqrt(2))."
        )
        return out
    value = measured * unit_scale
    delta = value - base.value
    ratio = value / base.value if base.value else float("nan")
    out.extend([
        "| Quantity | Schematic-level | Post-layout | Delta | Ratio |",
        "|---|---|---|---|---|",
        f"| {base.quantity} | {base.value:.4f} {base.unit} | "
        f"{value:.4f} {base.unit} | {delta:+.4f} {base.unit} | "
        f"{ratio:.3f}x |",
        "",
        f"- **Schematic-level counterpart record**: "
        f"`sim/comparator-decision/records/{base.record_id}.md` "
        f"({base.conditions})",
        schematic_comparison(base.record_id, simulation_versions(pdk.resolve())),
    ])
    return out


# --- Deck preamble + stimulus templates (issue #237).
#
# Nine deck builders opened with the same `.lib/.temp/.param/Vdd` block, six
# carried the same `Vclk CLK 0 PULSE(...)` line, and four the same
# `Vinp`/`Vinn` differential pair -- nine copies of the preamble across six
# files after #224's split, which is exactly the state in which a
# stimulus-shape change gets made in five places and missed in the sixth.
# These three helpers are the single copies. The contract is byte-identity:
# every deck built through them is textually identical to its pre-#237
# inline copy, which sim/tests/test_comparator_decision.py's verbatim deck
# assertions and #237's pre/post dump guard directly.

def _deck_preamble(
    info: pdk.PdkInfo, corner: str, temp_c: float, title: str, *,
    params: str = "", rndseed: int | None = None, vdd: float = VDD,
) -> list[str]:
    """The `.lib/.temp/.param/Vdd` head every DUT deck opens with.

    `title` is the deck's own first `*` comment line (deck-specific, kept at
    the call site). `params` is any extra `.param` assignment appended to
    the vdd line -- e.g. the latch-noise deck's ` vcmo = ...` tail, leading
    space included. `rndseed`, when given, emits `.option rndseed=` between
    the `.param` line and the blank line ahead of `Vdd`, the exact position
    the seeded decks already used. `_trnoise_calibration_deck` deliberately
    does not route through this: it is PDK-free by design. `vdd` overrides the
    nominal supply (only `power` does, for its supply-endpoint points)."""
    lines = [
        title,
        f".lib {info.ngspice_lib} {corner}",
        f".temp {temp_c}",
        f".param vdd_val = {vdd}{params}",
    ]
    if rndseed is not None:
        lines.append(f".option rndseed={rndseed}")
    lines += ["", "Vdd VDD 0 dc {vdd_val}"]
    return lines


def _clock_stimulus(evaluate_ns: float, period_ns: float) -> str:
    """The `Vclk CLK 0 PULSE(...)` line six deck builders share: RESET_NS of
    reset, a RESET_TR_NS-ramped edge at each transition, `evaluate_ns` of
    evaluate phase, one `period_ns` cycle."""
    return (
        f"Vclk CLK 0 PULSE(0 {{vdd_val}} {RESET_NS}n {RESET_TR_NS}n {RESET_TR_NS}n "
        f"{evaluate_ns}n {period_ns}n)"
    )


def _input_split_stimulus(vindiff_v: float) -> list[str]:
    """The ideal differential input pair four deck builders share:
    `vindiff_v` split symmetrically around VCM. The two noise-tran decks
    append their `TRNOISE(...)` tails as explicit call-site lines rather
    than growing this a flag, and `reset`/`noise`'s common-mode `{VCM}`
    bias pair is a different stimulus, not a variant of it."""
    return [
        f"Vinp VINP 0 dc {VCM + vindiff_v / 2}",
        f"Vinn VINN 0 dc {VCM - vindiff_v / 2}",
    ]


def _dut_lines() -> str:
    return _dut_fragment().read_text()


def _dut_devices() -> dict[str, list[str]]:
    """Parse the selected DUT fragment into {instance name: [token, ...]}.

    This exists so derived sub-model decks (the `noise` sub-command's
    loop-broken model) are built from the SAME device lines the schematic
    netlister emitted, rather than from sizing transcribed into this file by
    hand. Before issue #24 the noise sub-model carried its own hardcoded
    copy of the placeholder DUT's W/L values, which silently would not have
    tracked design/comparator.sch's real sizing.
    """
    return _parse_devices(_dut_lines())


def _dut_device_line(name: str, *, nodes: list[str] | None = None) -> str:
    """Re-emit one parsed DUT device instance, optionally on different nodes.

    `nodes`, when given, replaces the instance's four terminal nodes
    (d g s b) -- used by the noise sub-model to diode-connect a device.
    Everything after the terminals (model name, W/L and the netlister's
    geometry parameters) is passed through untouched.
    """
    tokens = _dut_devices()[name]
    tail = tokens[4:]
    terminals = nodes if nodes is not None else tokens[:4]
    return " ".join([name, *terminals, *tail])


def _run(deck_text: str, scratch_dir: Path, log_name: str) -> str:
    return toolchain.run_ngspice(deck_text, scratch_dir, log_name)


def _run_many(
    jobs: list[tuple[str, str]], scratch_dir: Path, workers: int = 1,
) -> dict[str, str]:
    """Run a batch of independent (log_name, deck_text) ngspice jobs, in
    parallel when `workers` > 1. Every deck in a batch must be independent
    of every other's result -- the callers that use this (the `offset`
    draws/negative-control runs, the `regen` sweep points, the `kickback`
    variants, and the `noise-tran` Monte Carlo seeds) are single-shot
    transient analyses whose only shared state is the scratch directory
    (each job writes its own uniquely-named log/csv pair). Threads, not
    processes: `toolchain.run_ngspice` blocks on a subprocess, so the GIL
    is released for the whole wait and a ThreadPoolExecutor parallelizes
    the ngspice invocations themselves. Issue #41's campaign sized this:
    a single pick-off transient costs ~21s wall (model-library load
    dominates), and the O(100s)-draw offset campaign plus the
    transient-noise Monte Carlo are thousands of such runs.
    """
    if workers <= 1 or len(jobs) <= 1:
        return {name: _run(deck, scratch_dir, name) for name, deck in jobs}
    import concurrent.futures
    results: dict[str, str] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_run, deck, scratch_dir, name): name
            for name, deck in jobs
        }
        for future in concurrent.futures.as_completed(futures):
            results[futures[future]] = future.result()
    return results


def _resolve_pdk_line(info: pdk.PdkInfo) -> str:
    return f"{info.variant} @ {pdk.resolved_commit(info)}"


def _begin_dut_record(
    subdir: str,
    netlist_text_fn: Callable[[pdk.PdkInfo], str] | None = None,
) -> tuple[pdk.PdkInfo, str, str, Path, Path]:
    """Shared head, the counterpart of `_finalize_record` below: resolve the
    PDK, mint a record id, hash + snapshot the DUT netlist, and create the
    per-record log directory the caller drops its raw ngspice logs into.

    `netlist_text_fn` selects what the snapshot hashes. None (the default)
    snapshots the committed DUT fragment file -- what the five sub-commands
    that simulate that fragment verbatim want. A callable is handed the
    `info` this seam resolves (so this stays the single `pdk.resolve()`)
    and its returned deck text is snapshotted instead -- what the two
    reduced-sub-model records (`noise`, and `noise-tran`'s pick-off) need,
    because the deck those records ran is not the committed fragment, and
    snapshotting anything else would misstate the netlist the record's
    numbers come from.

    Returns `(info, record_id, netlist_sha, record_path, logs_dir)`, where
    `logs_dir` is `<EXPERIMENT_DIR>/<subdir>/<record_id>` -- `subdir` is
    `"corners"` for the deterministic sweeps, `"mc-draws"` for the Monte
    Carlo runner, and `netlist_text_fn` is the other axis callers vary
    along."""
    info = pdk.resolve()
    # Atomic, exclusive reservation of the whole namespace (issue #144):
    # never reuses an existing record id / log directory / snapshot.
    resv = evidence.reserve_record(EXPERIMENT_DIR, (subdir,))
    record_id = resv.record_id
    if netlist_text_fn is None:
        netlist_sha = evidence.sha256_file(_dut_fragment())
        evidence.write_netlist_snapshot(EXPERIMENT_DIR, record_id, _dut_fragment())
    else:
        netlist_text = netlist_text_fn(info)
        netlist_sha = evidence.sha256_text(netlist_text)
        evidence.write_netlist_snapshot_text(EXPERIMENT_DIR, record_id, netlist_text)
    record_path = resv.record_path
    logs_dir = resv.log_dirs[subdir]
    return info, record_id, netlist_sha, record_path, logs_dir


def _finalize_record(
    lines: list[str],
    record_path: Path,
    info: pdk.PdkInfo,
    netlist_sha: str,
    cmd: str,
    extra: dict[str, str] | None = None,
    supersedes: str = "",
) -> Path:
    """Shared tail: append the environment block + append-only footer and
    write the record. `cmd` is the subcommand name, used in the "Written by"
    attribution. The PDK and ngspice identity lines are resolved here from
    `info` so no caller has to repeat that derivation."""
    pdk_line, ngspice_line = simulation_versions(info)
    lines.extend(evidence.environment_block(
        pdk_line=pdk_line, ngspice_line=ngspice_line,
        netlist_sha256=netlist_sha,
        extra=extra,
    ))
    lines.append("")
    lines.extend(evidence.footer_lines(f"sim/comparator-decision/run.py {cmd}", supersedes))
    return evidence.publish_record(record_path, "\n".join(lines))


# --- Resumable chunked campaigns (issues #100 and #154; one base since #429).
#
# `offset` and `noise-tran` each run campaigns far past any single command's
# wall-clock ceiling, and both solve it the same way: persist each deck's
# derived value under `--resume-dir` the moment the deck completes, stop an
# invocation cleanly on `--chunk-decks` / `--chunk-seconds`, and let a
# documented SEQUENCE of identical sub-ceiling commands stand in for the one
# command that cannot run. `ResumableCampaign` is that shared machinery,
# extracted from what had grown into two line-for-line copies (offset.py's
# issue #154 store and noise_tran.py's issue #100 store); the subclasses keep
# only what actually differs. The on-disk layout -- `<root>/campaign.json`
# plus `<root>/decks/<key>.json`, and the per-campaign schema constants --
# is a COMPATIBILITY SURFACE: in-flight resume directories written before
# the consolidation must keep resuming, so nothing here may change what is
# written, when it is written, or what a resumed deck is trusted for.

_MISSING = object()


class CampaignIncomplete(RuntimeError):
    """A chunked invocation stopped on its own budget with decks outstanding.

    Raised INSTEAD of returning a result, so no caller can write a record
    from a partial campaign: a partial record would state an N on its face
    that its own statistics were not computed at. The resume directory is
    left valid; re-running the identical command continues from where this
    invocation stopped.
    """

    def __init__(self, message: str, *, stage: str, resume_dir: Path,
                 completed: int, total: int) -> None:
        super().__init__(message)
        self.stage = stage
        self.resume_dir = resume_dir
        self.completed = completed
        self.total = total


class ResumableCampaign:
    """Per-deck result store for one chunked campaign.

    Two modes behind one interface, so the statistics downstream are
    computed by exactly the same code either way:

      * EPHEMERAL (`root=None`) -- the un-chunked behaviour the bench
        always had: every stage's decks run in ONE batch at the caller's
        `--jobs` width, their derived values are used immediately, nothing
        is persisted.
      * RESUMABLE (`root=<dir>`) -- each deck's derived value is written to
        `<root>/decks/<key>.json` (atomically: write tmp + `os.replace`)
        as soon as that deck completes, and a deck whose file is already
        there is not re-run. Decks are dispatched in batches of `--jobs`
        so persistence keeps up with completion.

    A truncated or unreadable deck file is treated as missing and re-run:
    a kill can land mid-write, and re-running one deck is always cheaper
    and safer than trusting a partial one.

    `<root>/campaign.json` holds the campaign KEY -- the `key` dict the
    subclass passes, plus its schema constant -- and a mismatch is refused
    loudly rather than silently mixing two campaigns' decks into one
    record. That is the property that makes a resume directory safe to
    point a second command at.

    Subclasses supply the schema constant (`_SCHEMA`), their
    `*CampaignIncomplete` exception (`_incomplete`), the campaign label the
    stop message names (`_label`), `total_decks`, the deck payload shape
    (`load_deck` / `store_deck`, plus the `_cached_*` accessors), and
    `_file_key` where deck names are not directly portable filenames.
    """

    _SCHEMA: int
    _incomplete: type[CampaignIncomplete]
    _label: str

    def __init__(
        self, root: Path | None = None, key: dict | None = None,
        chunk_decks: int | None = None, chunk_seconds: float | None = None,
        quiet: bool = False,
    ) -> None:
        if root is None and (chunk_decks is not None or chunk_seconds is not None):
            raise ValueError(
                "--chunk-decks / --chunk-seconds need --resume-dir: a chunk "
                "budget without a directory to persist into would throw "
                "away every deck it ran"
            )
        self.root = Path(root) if root is not None else None
        self.key = dict(key or {})
        self.chunk_decks = chunk_decks
        self.chunk_seconds = chunk_seconds
        self.quiet = quiet
        self._ran = 0
        self._started = time.monotonic()
        if self.root is not None:
            self._open()

    # --- resume-directory layout ------------------------------------------

    @property
    def manifest_path(self) -> Path:
        return self.root / "campaign.json"

    @property
    def decks_dir(self) -> Path:
        return self.root / "decks"

    def _manifest(self) -> dict:
        return dict(self.key, schema=self._SCHEMA)

    def _open(self) -> None:
        self.decks_dir.mkdir(parents=True, exist_ok=True)
        want = self._manifest()
        if self.manifest_path.exists():
            try:
                have = json.loads(self.manifest_path.read_text())
            except ValueError as exc:
                raise RuntimeError(
                    f"{self.manifest_path} is not readable JSON ({exc}) -- "
                    "point --resume-dir at a fresh directory"
                ) from exc
            if have != want:
                differing = sorted(
                    k for k in set(have) | set(want) if have.get(k) != want.get(k)
                )
                raise RuntimeError(
                    f"--resume-dir {self.root} holds a DIFFERENT campaign: "
                    + ", ".join(
                        f"{k}={have.get(k)!r} on disk vs {want.get(k)!r} requested"
                        for k in differing
                    )
                    + ". Resuming across a changed campaign key would mix two "
                    "campaigns' decks into one record -- use a fresh "
                    "--resume-dir for the new configuration."
                )
        else:
            self._store_json(self.manifest_path, want)

    @staticmethod
    def _store_json(path: Path, payload: dict) -> None:
        tmp = path.parent / (path.name + ".tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
        os.replace(tmp, path)

    def _load_json(self, path: Path):
        """A truncated or unreadable file is reported MISSING, not fatal: a
        kill can land mid-write, and re-running one deck is always cheaper
        and safer than trusting a partial one. (The writes above are atomic
        via `os.replace`, so this should not happen -- but "should not" is
        not the bar for a file the ceiling is expected to interrupt.)"""
        if not path.exists():
            return _MISSING
        try:
            return json.loads(path.read_text())
        except (ValueError, OSError):
            return _MISSING

    @staticmethod
    def _file_key(name: str) -> str:
        """Deck name -> filename stem; overridden where a campaign's deck
        names are not directly portable filenames."""
        return name

    def _deck_path(self, name: str) -> Path:
        return self.decks_dir / f"{self._file_key(name)}.json"

    # --- one deck's derived value; the payload shape is the subclass's ----

    def load_deck(self, name: str):
        raise NotImplementedError

    def store_deck(self, name: str, value, log: str) -> None:
        raise NotImplementedError

    def _cached_value(self, cached):
        """What `resolve`'s result gets for a deck loaded off disk."""
        return cached

    def _cached_log(self, cached):
        """A persisted deck's raw ngspice log for `resolve`'s `logs` side
        dict, or None when the campaign does not persist per-deck logs."""
        return None

    # --- progress and the chunk budget ------------------------------------

    def total_decks(self) -> int:
        raise NotImplementedError

    def completed_decks(self) -> int:
        """Decks whose file is present AND loadable: a truncated deck file
        (kill mid-write) is not a completed deck, so the stop message's
        count never overstates what a resume inherits."""
        if self.root is None:
            return 0
        return sum(1 for p in self.decks_dir.glob("*.json")
                   if self.load_deck(p.stem) is not _MISSING)

    def _budget_spent(self) -> bool:
        if self.chunk_decks is not None and self._ran >= self.chunk_decks:
            return True
        if self.chunk_seconds is not None:
            return (time.monotonic() - self._started) >= self.chunk_seconds
        return False

    def _stop(self, stage: str) -> None:
        completed = self.completed_decks()
        total = self.total_decks()
        elapsed = time.monotonic() - self._started
        raise self._incomplete(
            f"{self._label} campaign INCOMPLETE and RESUMABLE -- stopped in "
            f"stage '{stage}' on this invocation's chunk budget after "
            f"{self._ran} deck(s) / {elapsed / 60:.1f} min. {completed} of "
            f"{total} campaign decks are complete in {self.root}. NO record "
            "was written (a partial campaign must never produce one). "
            "Re-run the IDENTICAL command to continue from here; the record "
            "is emitted by the invocation that completes the last deck.",
            stage=stage, resume_dir=self.root, completed=completed, total=total,
        )

    # --- the one place decks are dispatched -------------------------------

    def resolve(
        self, stage: str, builds: list, extract, run_batch, jobs: int = 1,
        logs: dict[str, str] | None = None,
    ) -> dict:
        """Return `{deck name: derived value}` for every `(name, build)` in
        `builds`, running only the decks not already persisted.

        `run_batch(batch)` runs one batch of `(name, build)` pairs and
        returns their ngspice logs; `extract(name)` reads that deck's
        derived value out of the scratch directory right after it ran.
        Raises the campaign's `*CampaignIncomplete` if the chunk budget
        runs out with decks still pending.
        """
        values: dict = {}
        pending: list = []
        for name, deck in builds:
            cached = self.load_deck(name)
            if cached is _MISSING:
                pending.append((name, deck))
            else:
                values[name] = self._cached_value(cached)
                cached_log = self._cached_log(cached)
                if logs is not None and cached_log is not None:
                    logs[name] = cached_log
        if self.root is not None and not self.quiet:
            print(f"  [{stage}] {len(values)} of {len(builds)} decks already in "
                  f"{self.root}, {len(pending)} to run")
        # Ephemeral mode dispatches the whole stage as ONE batch -- byte-for-
        # byte the call the un-chunked runner always made, including its
        # `--jobs`-wide parallelism across the entire stage.
        width = len(pending) if self.root is None else max(1, jobs)
        index = 0
        while index < len(pending):
            if self._budget_spent():
                self._stop(stage)
            batch = pending[index:index + width]
            batch_logs = run_batch(batch)
            if logs is not None:
                logs.update(batch_logs)
            for name, _deck in batch:
                value = extract(name)
                self.store_deck(name, value, batch_logs[name])
                values[name] = value
            self._ran += len(batch)
            index += len(batch)
        return values
