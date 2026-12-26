"""Freshness and calibration of the comparator's extracted T1 offset campaign."""

import math
import statistics
import sys
from pathlib import Path

from _gate_common import analog_citations, load_json, sha256_file

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim/comparator-decision"))
import offset  # noqa: E402

ROW_OFFSET_EXTRACTED = "offset_sigma_extracted"
MC_CORNERS = ["tt_mm", "ss_mm"]
MC_TEMP_C = 27
#: DR-005 nominal population and independent known-bad control.
MC_N = 200
MC_SEED = 1
# Four times nominal sigma separates the two Clopper-Pearson intervals at
# 95% confidence within the N=200 budget for the +/-15 mV window.
MC_CONTROL_SCALE = 4.0
MC_CONTROL_SEED = 424242
CONTROL_DESCRIPTION = (f"per-instance mismatch sigma scaled {MC_CONTROL_SCALE:g}x "
                       f"(monte_carlo.mismatch_scale), seed {MC_CONTROL_SEED}")
#: The extracted-DUT legs (issue #412): tt_mm plus the largest measured
#: post-layout cell of the N=16 evidence (ff_mm), not the schematic pair.
EXTRACTED_MC_CORNERS = ["tt_mm", "ff_mm"]
EXTRACTED_BODY = "offset-pickoff-extracted-body.spice"
EXTRACTED_CALIB_REPORT = "report-offset-extracted-calib.json"
# Divisor in the archived ff_mm nominal and 4x-control measurement cards.
# Those fleet reports are immutable. Recover their output mV before applying
# the interpolated ff calibration in --yield-step.
FF_ARCHIVED_GAIN = 32.367273
FF_CALIB_REPORT = "report-offset-extracted-calib-ff.json"
EXTRACTED_OFFSET_REPORTS = (
    EXTRACTED_CALIB_REPORT, FF_CALIB_REPORT,
    *(f"report-offset-extracted-{leg}-{corner}.json"
      for corner in EXTRACTED_MC_CORNERS for leg in ("mc", "ctl", "det")),
)
_ITEM6_LEGS = [*MC_CORNERS, *(f"extracted-{c}" for c in EXTRACTED_MC_CORNERS)]
ITEM6_REPORTS = {leg: f"yield/report-{leg}.json" for leg in _ITEM6_LEGS}
ITEM6_SAMPLES = {leg: f"yield/samples-{leg}.json" for leg in _ITEM6_LEGS}
# Keep the first ff_mm yield artifacts alongside their source reports.
ITEM6_REPORTS["extracted-ff_mm"] = "yield/report-extracted-ff_mm-calibrated.json"
ITEM6_SAMPLES["extracted-ff_mm"] = "yield/samples-extracted-ff_mm-calibrated.json"


def offset_yield_spec(row: str) -> dict:
    """DR-002/DR-005 offset grading parameters shared by generation and verification."""
    return {
        "confidence": 0.95,
        "target_ci_halfwidth": 0.01,
        "measurements": {
            "vos_ir_mv": {"min": -15.0, "max": 15.0, "target_sigma": 3.0, "spec_row": row},
        },
    }


def sample_provenance(corners: list[str]) -> dict:
    return {
        "seed": MC_SEED,
        "rng": "ngspice AGAUSS per-instance mismatch (sky130 mc_mm_switch)",
        "draws_per_population": MC_N,
        "common_random_numbers": False,
        "corner_matrix": corners,
    }


def supporting_reports(directory: Path, corner: str) -> dict[str, Path]:
    return {
        "calibration": directory / (FF_CALIB_REPORT if corner == "ff_mm" else EXTRACTED_CALIB_REPORT),
        "mismatch_off": directory / f"report-offset-extracted-det-{corner}.json",
    }


def calib_points(report: dict) -> tuple[list[float], list[float]]:
    """(vindiff_mv, pkdiff_mv) pairs of a calibration report, refused unless
    they are exactly the configured sweep."""
    xs: list[float] = []
    ys: list[float] = []
    for corner in report.get("corners", []):
        params = (corner.get("params") or {})
        if "vind_diff_mv" not in params:
            continue
        for m in corner.get("measurements", []):
            if m.get("name") == "pkdiff_mv" and isinstance(m.get("value"), (int, float)):
                xs.append(float(params["vind_diff_mv"]))
                ys.append(float(m["value"]))
    expected = sorted(offset.VINDIFF_GAIN_CAL_MV)
    measured = sorted(xs)
    if measured != expected:
        raise SystemExit(
            "pkdiff_mv measurements do not match the configured sweep: "
            f"expected vind_diff_mv {expected}, found {measured}"
        )
    return xs, ys


def fit_slope_from_calib_report(report: dict, process: str = "tt") -> float:
    """Least-squares slope with a free intercept. The extracted DUT has a
    systematic offset, so a fit forced through zero overstates its gain and
    understates every input-referred sigma derived from it."""
    if Path(report["netlist"]["path"]).name != EXTRACTED_BODY:
        raise ValueError("calibration must use the extracted pick-off body")
    if report.get("status") != "pass" or any(
        c.get("process") != process or c.get("temperature_c") != MC_TEMP_C
        or c.get("status") != "pass" for c in report["corners"]
    ):
        raise ValueError(f"expected a passing extracted {process}/{MC_TEMP_C} C calibration")
    xs, ys = calib_points(report)
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    slope = (sum((x - mx) * (y - my) for x, y in zip(xs, ys))
             / sum((x - mx) ** 2 for x in xs))
    if not math.isfinite(slope) or slope <= 0:
        raise ValueError(f"invalid extracted {process} pick-off gain: {slope}")
    return slope


def _ff_referral(calibration: Path) -> dict:
    if not calibration.is_file():
        raise SystemExit(f"missing {calibration.name}: run the interpolated ff sweep first")
    gain = fit_slope_from_calib_report(load_json(calibration, "ff calibration"), "ff")
    return {
        "formula": "sample_mV * archived_gain / ff_gain",
        "archived_gain": FF_ARCHIVED_GAIN,
        "ff_gain": gain,
        "fit": "least-squares slope with free intercept",
        "calibration": calibration.name,
        "calibration_sha256": sha256_file(calibration),
    }


def _input_referred(samples: list[float], ff_gain: float) -> list[float]:
    return [value * FF_ARCHIVED_GAIN / ff_gain for value in samples]


def calibrate_ff_samples(doc: dict, calibration: Path) -> None:
    """Convert both populations from the measurement-card gain to the measured ff gain."""
    referral = _ff_referral(calibration)
    measurement, = doc["measurements"]
    if measurement["name"] != "vos_ir_mv" or measurement["unit"] != "mV":
        raise ValueError("expected input-referred offset in mV")
    for population in (measurement, measurement["negative_control"]):
        population["samples"] = _input_referred(population["samples"], referral["ff_gain"])
    doc["derivation"]["input_referral"] = referral


def _repo_path(root: Path, base: Path, name: str) -> Path:
    """Resolve a path recorded in evidence, confined to the checkout."""
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError(f"invalid campaign path: {name!r}")
    path = (base / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(f"campaign path outside repository: {name}")
    return path


def _draws(report: dict, corner: str, scale: float) -> list[float]:
    """Read the N independent or mismatch-off draws from the indicated leg."""
    mc = report["environment"]["monte_carlo"]
    seed = MC_CONTROL_SEED if scale == MC_CONTROL_SCALE else MC_SEED
    if (mc["seed"], mc["n"], mc.get("mismatch_scale", 1)) != (seed, MC_N, scale):
        raise ValueError(f"expected {corner} N={MC_N}, seed {seed}, mismatch scale {scale:g}")
    name = "pkdiff_mv" if scale == 0 and corner == "ff_mm" else "vos_ir_mv"
    draws = report["corners"]
    if report["status"] != "pass" or len(draws) != MC_N:
        raise ValueError(f"expected {MC_N} passing {corner} draws")
    values = []
    for draw in draws:
        measurement, = draw["measurements"]
        if ((draw["process"], draw["temperature_c"], draw["status"]) != (corner, MC_TEMP_C, "pass")
                or (measurement["name"], measurement["unit"], measurement["status"]) != (name, "mV", "pass")
                or not math.isfinite(measurement["value"])):
            raise ValueError(f"invalid {corner} {name} draw at {draw['corner_id']}")
        values.append(measurement["value"])
    return values


def _source_paths(root: Path, derivation: dict, corner: str) -> dict[str, Path]:
    paths = {role: _repo_path(root, root, derivation[role]["path"])
             for role in ("nominal", "negative_control")}
    # Older sample documents identify the ancillary legs alongside the
    # nominal report. The ff correction also records its calibration name.
    directory = paths["nominal"].parent
    for role, default in supporting_reports(directory, corner).items():
        if role in derivation:
            paths[role] = _repo_path(root, root, derivation[role]["path"])
        elif role == "calibration" and corner == "ff_mm":
            name = derivation.get("input_referral", {}).get("calibration", default.name)
            paths[role] = _repo_path(root, directory, name)
        else:
            paths[role] = default
    return paths


def _read_sources(paths: dict, derivation: dict, samples: Path, body_hash: str) -> tuple[dict, list[str]]:
    reports = {}
    problems = []
    for role, path in paths.items():
        if not path.is_file():
            problems.append(f"missing: {path.name}")
            continue
        if role in derivation and derivation[role].get("content_hash") != sha256_file(path):
            problems.append(f"stale {role} source for {samples.name}: expected {path.name}")
        report = reports[role] = load_json(path, role)
        env = report["environment"]
        measured = env.get("netlist_sha256")
        remote = env.get("remote") or {}
        if measured != body_hash:
            problems.append(f"stale extracted offset report: {path.name} measured {measured!r}, "
                            f"bodies/{EXTRACTED_BODY} hashes to {body_hash}")
        elif (report["provenance"]["input"]["content_hash"] != f"sha256:{body_hash}"
              or remote.get("spot") is not True or remote.get("netlist_closure_verified_by") != "worker"
              or body_hash not in {item["sha256"] for item in remote.get("runner_netlist_closure", [])}):
            problems.append(f"{path.name}: input provenance or Spot worker receipt disagrees with the body")
    return reports, problems


def _verified_yield_limits(root: Path, t1_dir: Path, report: dict, result: dict) -> dict:
    """Check the cited spec, effective settings and applied sigma target."""
    spec_path = t1_dir / "yield/spec-limits-extracted.json"
    spec = load_json(spec_path, "extracted offset specification")
    if spec != offset_yield_spec(ROW_OFFSET_EXTRACTED):
        raise ValueError(f"{spec_path.name} disagrees with the ratified offset limits")
    path = _repo_path(root, root, report["limits"])
    if path != spec_path and load_json(path, "cited offset limits") != spec:
        raise ValueError(f"{report['limits']} disagrees with the ratified offset limits")
    measurement = spec["measurements"]["vos_ir_mv"]
    limits = {key: measurement[key] for key in ("min", "max", "target_sigma")}
    if (result["limits"] != limits or result["sigma_target"]["k"] != limits["target_sigma"]
            or report["confidence"] != spec["confidence"]
            or report["target_ci_halfwidth"] != spec["target_ci_halfwidth"]
            or result["sample_size"]["target_ci_halfwidth"] != spec["target_ci_halfwidth"]):
        raise ValueError("yield grading disagrees with the ratified offset limits")
    return limits


def _check_yield_summary(result: dict, measurement: dict, limits: dict) -> list[str]:
    """A freshly pinned sample file must still support the numbers in the yield."""
    nominal = measurement["samples"]
    dist = result["distribution"]
    for key, value in (("mean", statistics.mean(nominal)), ("stddev", statistics.stdev(nominal)),
                       ("min", min(nominal)), ("max", max(nominal))):
        if not math.isclose(dist[key], value, rel_tol=1e-12, abs_tol=1e-12):
            return [f"stale yield distribution: {key} disagrees with nominal draws"]
    for role, values, summary in (("nominal", nominal, result),
                                  ("negative control", measurement["negative_control"]["samples"],
                                   result["negative_control"])):
        inside = sum(limits["min"] <= value <= limits["max"] for value in values)
        if summary["n"] != len(values) or summary["yield"]["empirical"]["estimate"] != inside / len(values):
            return [f"stale yield estimate or count for {role} draws"]
    return []


def check_offset_yield(root: Path, report: dict) -> tuple[str, list[str]]:
    """Verify the yield against its samples and their measured extraction."""
    t1_dir = root / "sim/comparator-decision/klt-t1"
    body_hash = sha256_file(t1_dir / "bodies" / EXTRACTED_BODY).removeprefix("sha256:")
    result, = report["measurements"]
    origin, = result["source_corners"]
    corner = origin.split("/")[0]
    if (corner not in EXTRACTED_MC_CORNERS or origin != f"{corner}/novdd/{MC_TEMP_C}C"
            or result["spec_row"] != ROW_OFFSET_EXTRACTED or result["name"] != "vos_ir_mv"
            or result["unit"] != "mV"):
        raise ValueError(f"unexpected extracted offset measurement at {origin}")

    samples = _repo_path(root, root, report["samples"])
    problems = []
    doc = load_json(samples, "offset samples")
    measurement, = doc["measurements"]
    if (measurement["source_corners"] != [origin] or measurement["name"] != "vos_ir_mv"
            or measurement["spec_row"] != ROW_OFFSET_EXTRACTED or measurement["unit"] != "mV"):
        raise ValueError(f"unexpected offset samples for {origin}")

    derivation = doc["derivation"]
    if (doc["provenance"] != sample_provenance(EXTRACTED_MC_CORNERS)
            or report["source"]["provenance"] != doc["provenance"]
            or derivation["negative_control"]["description"] != CONTROL_DESCRIPTION
            or measurement["negative_control"]["description"] != CONTROL_DESCRIPTION):
        problems.append(f"drifted: {corner} sample provenance or negative control")
    paths = _source_paths(root, derivation, corner)
    reports, source_errors = _read_sources(paths, derivation, samples, body_hash)
    problems.extend(source_errors)
    if problems:
        return corner, problems
    referral = None
    if len(set(_draws(reports["mismatch_off"], corner, 0))) != 1:
        problems.append(f"{paths['mismatch_off'].name}: mismatch-off draws have nonzero spread")
    if corner == "ff_mm":
        referral = _ff_referral(paths["calibration"])
        if derivation.get("input_referral") != referral:
            problems.append(f"drifted: ff_mm input referral for {samples.name}")
    else:
        gain = load_json(t1_dir / "offset-extracted-gain.json", "extracted measurement card gain")
        slope = fit_slope_from_calib_report(reports["calibration"])
        if (round(slope, 6) != gain["gain_v_per_v"]
                or _repo_path(root, t1_dir, gain["source"]) != paths["calibration"]):
            problems.append(f"{samples.name}: tt calibration disagrees with the measurement card gain")
    for role, scale, population in (("nominal", 1, measurement),
                                    ("negative_control", MC_CONTROL_SCALE, measurement["negative_control"])):
        expected = _draws(reports[role], corner, scale)
        if referral is not None:
            expected = _input_referred(expected, referral["ff_gain"])
        if population["samples"] != expected:
            problems.append(f"drifted: {corner} {role} samples disagree with the measured draws")
    if not problems:
        limits = _verified_yield_limits(root, t1_dir, report, result)
        problems.extend(_check_yield_summary(result, measurement, limits))
    return corner, problems


def check_offset_citations(root: Path, manifest: dict) -> list[str]:
    """Follow the graded yield to its samples and their measured inputs."""
    problems = []
    measured_corners = set()
    for entry in analog_citations(manifest, "6"):
        rel = entry.get("file")
        try:
            report = load_json(_repo_path(root, root, rel), "offset yield")
            if (ROW_OFFSET_EXTRACTED not in (entry.get("rows") or [])
                    and not any(m.get("spec_row") == ROW_OFFSET_EXTRACTED
                                for m in report.get("measurements", []))):
                continue
            corner, errors = check_offset_yield(root, report)
            if entry.get("content_hash") != sha256_file(_repo_path(root, root, report["samples"])):
                errors.append(f"citation pin mismatch: {rel} must pin its campaign samples")
            problems.extend(errors)
            if not errors:
                measured_corners.add(corner)
        except (AttributeError, KeyError, OSError, TypeError, ValueError, SystemExit) as error:
            problems.append(f"invalid extracted offset citation {rel}: {error}")
    try:
        spec_rows = manifest.get("spec_rows") or {}
        rows = spec_rows.get("6.analog", spec_rows.get("6", []))
        required = any(row.get("id") == ROW_OFFSET_EXTRACTED and not row.get("gap") for row in rows)
    except (AttributeError, TypeError):
        return problems + ["invalid item-6 spec_rows declaration"]
    if required or measured_corners:
        missing = [corner for corner in EXTRACTED_MC_CORNERS if corner not in measured_corners]
        if missing:
            problems.append(f"missing extracted offset corner(s): {', '.join(missing)}")
    return problems
