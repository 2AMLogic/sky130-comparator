#!/usr/bin/env python3
"""Zero-overdrive gain calibration of the extracted `offset` records (#504).

`run.py offset` refers every Monte Carlo draw's pick-off to the input with
ONE gain: a zero-intercept least-squares slope through four ideal-device
points at +1, +2, +5 and +10 mV (`offset.py`, "Gain calibration"). On the
extracted DUT that gain exceeds the measured 0 -> +1 mV secant. The
mismatch-disabled control has a positive pick-off at zero input, and
successive measured secants decrease over the calibrated range. Dividing
the same draws by the larger gain gives a smaller input-referred spread.

This script re-derives, per corner, from ONLY what an archived record prints
(its four calibration pairs, the positive-control mean and stdev, and the
negative-control mean). Records written since #515 print the calibration
pick-offs and f(0) at full precision. Both G_to and G_0 must reproduce the
gain printed to four decimal places.

  G_to    the record's own zero-intercept fit (reproduced as a check);
  G_0     the proposed near-zero calibration, the 0 -> +1 mV secant from the
          measured zero-input endpoint y0 = negctrl_mean * G_to;
  G_free  a free-intercept least-squares line through the four points (the
          average slope over +1..+10 mV, weighted toward the large inputs);
  G_quad  the tangent at zero of a quadratic through 0, +1 and +2 mV,
          a sensitivity check on the secant convention. G_0 and G_quad
          both estimate the unmeasured derivative at zero.

The script reports 3*sigma under each gain with the sampling interval from the
exact chi-squared pivot. The records' stdev is a population stdev
(`statistics.pstdev`), so N*s_p^2/sigma^2 ~ chi2(N-1) for i.i.d. Gaussian
draws; no normal approximation is made (at N=16 it would be poor).

Stdlib only. Reads the append-only records, writes nothing, runs no ngspice.
The schematic N=16 counterparts are read the same way for one companion
observation (the same convention on transfers that bend the other way);
they are not re-dispositioned here.

    python3 sim/comparator-decision/offset-gain-calibration.py          # tables
    python3 sim/comparator-decision/offset-gain-calibration.py --json   # machine
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RECORDS_DIR = REPO_ROOT / "sim" / "comparator-decision" / "records"

TARGET_MV = 15.0
STRETCH_MV = 8.0
CONFIDENCE = 0.95

#: The five corrected 27 C extracted `_mm` records the characterization
#: report's row 1 cites (the a22c816 reissues: 0.35 um geometry, f6eeac7 pin).
EXTRACTED_N16_RECORDS: tuple[tuple[str, str], ...] = (
    ("tt_mm", "20261122-123618-a22c816"),
    ("ss_mm", "20261122-123619-a22c816"),
    ("ff_mm", "20261122-123620-a22c816"),
    ("sf_mm", "20261122-123621-a22c816"),
    ("fs_mm", "20261122-123622-a22c816"),
)

#: Their schematic counterparts, for the companion observation only: the same
#: zero-intercept convention on transfers that bend the other way.
SCHEMATIC_N16_RECORDS: tuple[tuple[str, str], ...] = (
    ("tt_mm", "20261121-073855-4d73da9"),
    ("ss_mm", "20261121-074337-4d73da9"),
    ("ff_mm", "20261121-074654-4d73da9"),
    ("sf_mm", "20261121-075012-4d73da9"),
    ("fs_mm", "20261121-075327-4d73da9"),
)

GAIN_KEYS: tuple[tuple[str, str], ...] = (
    ("to", "G_to"), ("zero", "G_0"), ("free", "G_free"), ("quadratic", "G_quad"),
)


# ---------------------------------------------------------------------------
# Record parsing
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class OffsetRecord:
    record_id: str
    corner: str
    n: int
    gain_recorded: float          # V/V, the record's zero-intercept fit
    cal_points: tuple[tuple[float, float], ...]  # (Vindiff mV, pick-off V)
    mean_v: float                 # positive-control mean, input-referred (under G_to)
    stdev_v: float                # positive-control stdev, input-referred (under G_to)
    min_v: float                  # smallest draw, input-referred (under G_to)
    max_v: float                  # largest draw, input-referred (under G_to)
    negctrl_mean_mv: float        # negative-control mean, input-referred (under G_to)
    negctrl_stdev_mv: float       # must be 0
    negctrl_mean_hw_mv: float     # rounding half-width of the printed control mean
    # Records written since #515 print these; archived records leave them None.
    zero_input_v: float | None = None      # f(0): mean raw control pick-off (V)
    plus_one_v: float | None = None        # f(+1 mV), full precision (V)
    gain_zero_recorded: float | None = None  # V/V, the record's printed G_0


def _section(text: str, heading: str) -> str:
    """The body of one `## ` section, up to the next `## ` heading."""
    start = text.index(heading)
    end = text.find("\n## ", start + len(heading))
    return text[start:end if end != -1 else len(text)]


def _first(pattern: str, text: str) -> str:
    m = re.search(pattern, text, re.M)
    if not m:
        raise ValueError(f"record does not match /{pattern}/")
    return m.group(1)


def _table_floats(section: str, ncols: int) -> list[list[float]]:
    """Numeric `| a | b | ... |` rows (ncols cells) of a record's markdown table."""
    pat = r"^\| " + r" \| ".join([r"([0-9.e+-]+)"] * ncols) + r" \|$"
    return [[float(c) for c in row] for row in re.findall(pat, section, re.M)]


def parse_record(text: str) -> OffsetRecord:
    """Extract what the gain analysis needs from one `offset` record's text."""
    record_id = _first(r"^- \*\*Record ID\*\*: (\S+)", text)
    head = text[:text.index("## Gain calibration")]
    corner = _first(r"mismatch corner `([a-z_]+_mm)`", head)
    n = int(_first(r"N=(\d+), seed=", head))
    gain = float(_first(r"input-referred gain of (-?[0-9.]+) V/V", head))
    stdev_v = float(_first(r"\(mismatch ENABLED\) offset stdev=([0-9.e+-]+) V", head))

    cal = _section(text, "## Gain calibration")
    cal_points = tuple((x, y) for x, y in _table_floats(cal, 2))
    fitted = float(_first(r"Fitted gain \(zero-intercept least squares\): \*\*(-?[0-9.]+) V/V", cal))
    if abs(fitted - gain) > 1e-9:
        raise ValueError(f"{record_id}: methodology gain {gain} != fitted gain {fitted}")

    dist = _section(text, "## Offset distribution")
    row = _table_floats(dist, 5)
    if len(row) != 1 or int(row[0][0]) != n:
        raise ValueError(f"{record_id}: offset distribution row not found / N mismatch")
    mean_v, min_v, max_v = row[0][1] * 1e-3, row[0][3] * 1e-3, row[0][4] * 1e-3

    nc = _section(text, "## Negative control")
    nrow = _table_floats(nc, 3)
    if len(nrow) != 1 or int(nrow[0][0]) != n:
        raise ValueError(f"{record_id}: negative control row not found / N mismatch")
    printed = _first(r"^\| " + str(n) + r" \| (-?[0-9.]+) \| [0-9.]+ \|$", nc)
    zero: dict[str, float] = {}
    if "\n## Zero-overdrive gain" in text:
        z = _section(text, "## Zero-overdrive gain")
        number = r"([0-9.e+-]+)"
        zero = {
            "zero_input_v": float(_first(r"^- \*\*f\(0\)\*\*.*: " + number + r" V$", z)),
            "plus_one_v": float(_first(r"^- \*\*f\(\+1 mV\)\*\*.*: " + number + r" V$", z)),
            "gain_zero_recorded": float(_first(
                r"^Zero-overdrive gain G_0 .*: \*\*" + number + r" V/V\*\*", z)),
        }
    decimals = len(printed.partition(".")[2])
    return OffsetRecord(
        record_id=record_id, corner=corner, n=n, gain_recorded=gain,
        cal_points=cal_points, mean_v=mean_v, stdev_v=stdev_v,
        min_v=min_v, max_v=max_v,
        negctrl_mean_mv=nrow[0][1], negctrl_stdev_mv=nrow[0][2],
        negctrl_mean_hw_mv=0.5 * 10.0 ** -decimals,
        **zero,
    )


def load_record(record_id: str) -> OffsetRecord:
    return parse_record((RECORDS_DIR / f"{record_id}.md").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Gains, in V/V, from (Vindiff mV, pick-off V) pairs
# ---------------------------------------------------------------------------

def through_origin_gain(points) -> float:
    """The records' own fit: min over G of sum (y - G x)^2, intercept forced to 0."""
    return sum(x * y for x, y in points) / sum(x * x for x, _ in points) * 1000.0


def free_intercept_fit(points) -> tuple[float, float]:
    """Ordinary least squares y = a + G x through all the points: (G V/V, a V)."""
    k = len(points)
    xm = sum(x for x, _ in points) / k
    ym = sum(y for _, y in points) / k
    g = sum((x - xm) * (y - ym) for x, y in points) / sum((x - xm) ** 2 for x, _ in points) * 1000.0
    return g, ym - g * xm / 1000.0


def one_mv_secant(start_v: float, end_v: float) -> float:
    """Signed gain in V/V between two pick-offs measured 1 mV apart."""
    return (end_v - start_v) * 1000.0


def zero_overdrive_gain(points, y0: float) -> float:
    """The 0 -> +1 mV secant of the ideal-device pick-off transfer, anchored on
    the measured zero-input endpoint y0 (V). points must carry the +1 mV point."""
    one = [y for x, y in points if abs(x - 1.0) < 1e-9]
    if len(one) != 1:
        raise ValueError("need exactly one +1 mV calibration point")
    return one_mv_secant(y0, one[0])


# ---------------------------------------------------------------------------
# Sampling interval on a stdev: exact chi-squared pivot
# ---------------------------------------------------------------------------

def _regularized_gamma(a: float, x: float, *, upper: bool = False) -> float:
    """Regularized gamma tail: series for P(a, x), continued fraction for Q(a, x)."""
    if x <= 0.0:
        return 1.0 if upper else 0.0
    log_pref = -x + a * math.log(x) - math.lgamma(a)
    if x < a + 1.0:
        ap, term, total = a, 1.0 / a, 1.0 / a
        for _ in range(100000):
            ap += 1.0
            term *= x / ap
            total += term
            if abs(term) < abs(total) * 1e-16:
                break
        lower_tail = total * math.exp(log_pref)
        return 1.0 - lower_tail if upper else lower_tail
    b = x + 1.0 - a
    c = 1e300
    d = 1.0 / b
    h = d
    for i in range(1, 100000):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < 1e-300:
            d = 1e-300
        c = b + an / c
        if abs(c) < 1e-300:
            c = 1e-300
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            break
    upper_tail = math.exp(log_pref) * h
    return upper_tail if upper else 1.0 - upper_tail


def chi2_cdf(x: float, k: int) -> float:
    return _regularized_gamma(k / 2.0, x / 2.0)


def chi2_ppf(p: float, k: int) -> float:
    """The p-quantile of chi2(k), by bisection on the CDF (k >= 1, 0 < p < 1)."""
    if not 0.0 < p < 1.0:
        raise ValueError("p must lie strictly between 0 and 1")
    lo, hi = 0.0, float(k)
    while chi2_cdf(hi, k) < p:
        hi *= 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if chi2_cdf(mid, k) < p:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-13 * hi:
            break
    return 0.5 * (lo + hi)


def sigma_interval_factors(n: int, confidence: float = CONFIDENCE) -> dict[str, float]:
    """Multipliers on a population stdev s_p of n draws.

    N s_p^2 / sigma^2 ~ chi2(N-1) for i.i.d. Gaussian draws, so with
    a = 1 - confidence the central `confidence` interval on sigma is
    s_p*sqrt(N/chi2_{1-a/2}) .. s_p*sqrt(N/chi2_{a/2}), and the one-sided
    upper bound at the same confidence is s_p*sqrt(N/chi2_a).
    """
    alpha = 1.0 - confidence
    k = n - 1
    return {
        "lower": math.sqrt(n / chi2_ppf(1.0 - alpha / 2.0, k)),
        "upper": math.sqrt(n / chi2_ppf(alpha / 2.0, k)),
        "upper_onesided": math.sqrt(n / chi2_ppf(alpha, k)),
    }


def upper_tail_p_value(sp: float, sigma0: float, n: int) -> float:
    """One-sided p-value for H0: sigma <= sigma0, using the N-denominator stdev."""
    statistic = n * (sp / sigma0) ** 2
    return _regularized_gamma((n - 1) / 2.0, statistic / 2.0, upper=True)


# ---------------------------------------------------------------------------
# Per-corner analysis
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CornerGainAnalysis:
    record: OffsetRecord
    y0_v: float                        # measured zero-input pick-off (V)
    stdev_out_v: float                 # pick-off stdev in output volts
    gains: dict[str, float]            # V/V, keyed as in GAIN_KEYS
    three_sigma_mv: dict[str, float]   # under each gain
    random_mean_mv: float              # draws' mean less the zero-input endpoint, at G_0
    random_mean_se_mv: float           # s_p(G_0) / sqrt(N-1)
    ci: dict[str, float]               # interval factors on sigma
    offset_range_mv: tuple[float, float]  # smallest/largest draw's input-referred
                                           # offset (pick-off - y0) / G_0, in mV
    consecutive_secants: tuple[float, ...]   # V/V: 0->1, 1->2, 2->5, 5->10 mV
    secants_from_zero: dict[float, float]    # V/V: 0->x for every calibrated x
    line_residuals_mv: tuple[float, ...]     # free-intercept line through (0, y0) + the
                                             # four points: residual at 0, 1, 2, 5, 10 mV
    intercept_leak_v_per_v: float      # y0 * sum(x)/sum(x^2): the intercept's share of G_to
    three_sigma_hw_mv: float           # rounding half-width on 3 sigma at G_0, from the
                                       # control mean's printed decimals

    def interval(self, gain: str) -> tuple[float, float]:
        s3 = self.three_sigma_mv[gain]
        return s3 * self.ci["lower"], s3 * self.ci["upper"]

    def upper_onesided(self, gain: str) -> float:
        return self.three_sigma_mv[gain] * self.ci["upper_onesided"]

    def stretch_p_value(self, gain: str) -> float:
        return upper_tail_p_value(self.three_sigma_mv[gain], STRETCH_MV, self.record.n)


def _check_recorded_gain(rec: OffsetRecord, name: str, calculated: float, printed: float) -> None:
    if rec.zero_input_v is None:
        # Archived tables rounded each pick-off to six significant digits.
        matches = abs(calculated - printed) <= 5e-4
    else:
        matches = round(calculated, 4) == printed
    if not matches:
        raise ValueError(f"{rec.record_id}: {name} {calculated:.4f} does not "
                         f"reproduce the record's {printed:.4f}")


def analyze(rec: OffsetRecord) -> CornerGainAnalysis:
    if rec.negctrl_stdev_mv != 0.0:
        raise ValueError(f"{rec.record_id}: negative control stdev is not 0")
    pts = rec.cal_points
    g_to = through_origin_gain(pts)
    _check_recorded_gain(rec, "through-origin gain", g_to, rec.gain_recorded)
    if rec.zero_input_v is None:
        # The archive only provides the printed fit and referred control mean.
        referral_gain = rec.gain_recorded
        y0_mv = rec.negctrl_mean_mv * referral_gain
        y0_v = y0_mv * 1e-3
    else:
        referral_gain = g_to
        y0_v = rec.zero_input_v
        y0_mv = y0_v * 1000.0
    stdev_out = rec.stdev_v * abs(referral_gain)
    # Three-point forward difference: the interpolating quadratic's tangent at zero.
    outputs_v = dict(pts)
    g0 = zero_overdrive_gain(pts, y0_v)
    if rec.zero_input_v is not None and rec.plus_one_v != outputs_v[1.0]:
        raise ValueError(f"{rec.record_id}: +1 mV pick-offs disagree between gain calibration "
                         f"({outputs_v[1.0]} V) and zero-overdrive gain ({rec.plus_one_v} V)")
    y1, y2 = outputs_v[1.0] * 1000.0, outputs_v[2.0] * 1000.0
    gains = {
        "to": g_to,
        "zero": g0,
        "free": free_intercept_fit(pts)[0],
        "quadratic": (4.0 * y1 - 3.0 * y0_mv - y2) / 2.0,
    }
    if rec.gain_zero_recorded is not None:
        _check_recorded_gain(rec, "G_0", gains["zero"], rec.gain_zero_recorded)
    for key, label in GAIN_KEYS:
        if gains[key] == 0.0:
            raise ValueError(f"{rec.record_id}: {label} is zero: input-referred spread is undefined")
    three_sigma = {k: 3.0 * stdev_out * 1000.0 / abs(g) for k, g in gains.items()}
    sigma_p_zero_mv = stdev_out * 1000.0 / abs(gains["zero"])

    # The transfer's shape over the calibrated range, in V/V.
    curve = [(0.0, y0_mv)] + [(x, y * 1000.0) for x, y in pts]
    consecutive = tuple(
        (yb - ya) / (xb - xa) for (xa, ya), (xb, yb) in zip(curve, curve[1:])
    )
    from_zero = {x: (y - y0_mv) / x for x, y in curve[1:]}
    # Compare the straight-line residuals at the five points with archive rounding.
    g_line, a_line = free_intercept_fit([(x, y * 1e-3) for x, y in curve])
    residuals = tuple(y - (a_line * 1000.0 + g_line * x) for x, y in curve)
    return CornerGainAnalysis(
        record=rec, y0_v=y0_v, stdev_out_v=stdev_out, gains=gains,
        three_sigma_mv=three_sigma,
        random_mean_mv=(rec.mean_v * referral_gain * 1000.0 - y0_mv) / gains["zero"],
        random_mean_se_mv=sigma_p_zero_mv / math.sqrt(rec.n - 1),
        ci=sigma_interval_factors(rec.n),
        offset_range_mv=tuple(sorted(
            (v * referral_gain * 1000.0 - y0_mv) / gains["zero"]
            for v in (rec.min_v, rec.max_v)
        )),
        consecutive_secants=consecutive,
        secants_from_zero=from_zero,
        line_residuals_mv=residuals,
        intercept_leak_v_per_v=y0_mv * sum(x for x, _ in pts) / sum(x * x for x, _ in pts),
        three_sigma_hw_mv=0.0 if rec.zero_input_v is not None else
        three_sigma["zero"] * rec.negctrl_mean_hw_mv * abs(referral_gain) / abs(y1 - y0_mv),
    )


def analyze_all() -> list[CornerGainAnalysis]:
    return [analyze(load_record(rid)) for _, rid in EXTRACTED_N16_RECORDS]


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

#: Markdown header + delimiter of each table the report reproduces verbatim.
GAINS_TABLE_HEAD = (
    "| Corner | Record | G_to (V/V) | G_0 (V/V) | G_free (V/V) | "
    "G_quad (V/V) | 3σ(G_to) mV | 3σ(G_0) mV | 3σ(G_free) mV | 3σ(G_quad) mV |\n"
    "|---|---|---|---|---|---|---|---|---|---|"
)
INTERVALS_TABLE_HEAD = (
    "| Corner | 95 % CI on 3σ(G_to) mV | 95 % CI on 3σ(G_0) mV | "
    "95 % CI on 3σ(G_free) mV | 95 % CI on 3σ(G_quad) mV | one-sided 95 % upper on 3σ(G_0) mV | "
    "one-sided p-value (H₀: 3σ ≤ 8 mV) at G_0 |\n|---|---|---|---|---|---|---|"
)
ENDPOINT_TABLE_HEAD = (
    "| Corner | zero-input endpoint y0 (mV at the pick-off) | y0 at G_0 (mV input) | "
    "draws' mean less y0, at G_0 (mV) | SE of that mean (mV) |\n|---|---|---|---|---|"
)
SCHEMATIC_TABLE_HEAD = (
    "| Corner | Record | G_to (V/V) | G_0 (V/V) | 3σ(G_to) mV | 3σ(G_0) mV | "
    "post-layout ÷ schematic at G_to | post-layout ÷ schematic at G_0 |\n"
    "|---|---|---|---|---|---|---|---|"
)


def _record_ref(r: CornerGainAnalysis) -> str:
    rel = RECORDS_DIR.relative_to(REPO_ROOT).as_posix()
    return f"`{r.record.corner}`/27 °C | `{rel}/{r.record.record_id}.md` | "


def _ci_text(pair: tuple[float, float]) -> str:
    return f"[{pair[0]:.4f}, {pair[1]:.4f}]"


def gains_table_rows(results: list[CornerGainAnalysis]) -> list[str]:
    """Markdown rows: corner, record path, the gains and 3 sigma under each."""
    rows = []
    for r in results:
        g, s = r.gains, r.three_sigma_mv
        rows.append(
            f"| {_record_ref(r)}{g['to']:.4f} | {g['zero']:.4f} | {g['free']:.4f} | "
            f"{g['quadratic']:.4f} | {s['to']:.4f} | **{s['zero']:.4f}** | "
            f"{s['free']:.4f} | {s['quadratic']:.4f} |"
        )
    return rows


def intervals_table_rows(results: list[CornerGainAnalysis]) -> list[str]:
    """Markdown rows: corner, 95 % CI on 3 sigma under each gain, one-sided
    95 % upper bound and upper-tail stretch p-value, both at G_0."""
    rows = []
    for r in results:
        rows.append(
            f"| `{r.record.corner}`/27 °C | " + " | ".join(
                _ci_text(r.interval(k)) for k, _ in GAIN_KEYS
            ) + f" | {r.upper_onesided('zero'):.4f} | "
            f"{r.stretch_p_value('zero'):.4f} |"
        )
    return rows


def endpoint_table_rows(results: list[CornerGainAnalysis]) -> list[str]:
    """Markdown rows: corner, the zero-input endpoint in output volts and
    input-referred at G_0, and the draws' mean once that endpoint is removed."""
    rows = []
    for r in results:
        rows.append(
            f"| `{r.record.corner}`/27 °C | {r.y0_v * 1000.0:.4f} | "
            f"{r.y0_v * 1000.0 / r.gains['zero']:.4f} | "
            f"{r.random_mean_mv:.4f} | {r.random_mean_se_mv:.4f} |"
        )
    return rows


def schematic_table_rows(
    schematic: list[CornerGainAnalysis], extracted: list[CornerGainAnalysis],
) -> list[str]:
    """Markdown rows: the schematic N=16 records at G_to and G_0, and the
    post-layout ÷ schematic ratio of 3 sigma under each gain (same seeds)."""
    post = {r.record.corner: r for r in extracted}
    rows = []
    for r in schematic:
        e = post[r.record.corner]
        rows.append(
            f"| {_record_ref(r)}{r.gains['to']:.4f} | {r.gains['zero']:.4f} | "
            f"{r.three_sigma_mv['to']:.4f} | {r.three_sigma_mv['zero']:.4f} | "
            f"{e.three_sigma_mv['to'] / r.three_sigma_mv['to']:.3f}× | "
            f"{e.three_sigma_mv['zero'] / r.three_sigma_mv['zero']:.3f}× |"
        )
    return rows


def _corner_json(r: CornerGainAnalysis) -> dict:
    return {
        "corner": r.record.corner, "record_id": r.record.record_id, "n": r.record.n,
        "gain_v_per_v": r.gains, "y0_v": r.y0_v, "stdev_out_v": r.stdev_out_v,
        "three_sigma_mv": r.three_sigma_mv,
        "three_sigma_rounding_hw_mv": r.three_sigma_hw_mv,
        "random_mean_mv": r.random_mean_mv, "random_mean_se_mv": r.random_mean_se_mv,
        "offset_range_mv": list(r.offset_range_mv),
        "ci_factors": r.ci,
        "ci_mv": {k: list(r.interval(k)) for k, _ in GAIN_KEYS},
        "upper_onesided_mv": {k: r.upper_onesided(k) for k, _ in GAIN_KEYS},
        "p_value_three_sigma_over_stretch": {
            k: r.stretch_p_value(k) for k, _ in GAIN_KEYS},
        "consecutive_secants_v_per_v": list(r.consecutive_secants),
        "secants_from_zero_v_per_v": {str(k): v for k, v in r.secants_from_zero.items()},
        "line_residuals_mv": list(r.line_residuals_mv),
        "intercept_leak_v_per_v": r.intercept_leak_v_per_v,
        "local_slope_v_per_v": r.gains["quadratic"],
    }


def to_json(results: list[CornerGainAnalysis], schematic: list[CornerGainAnalysis]) -> str:
    return json.dumps({
        "confidence": CONFIDENCE, "target_mv": TARGET_MV, "stretch_mv": STRETCH_MV,
        "corners": [_corner_json(r) for r in results],
        "schematic_corners": [_corner_json(r) for r in schematic],
    }, indent=1)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)
    results = analyze_all()
    schematic = [analyze(load_record(rid)) for _, rid in SCHEMATIC_N16_RECORDS]
    if args.json:
        print(to_json(results, schematic))
        return 0

    f = results[0].ci
    n = results[0].record.n
    print(f"N={n} draws per corner; exact chi-squared pivot, N s_p^2/sigma^2 ~ chi2({n - 1}).")
    print(f"95 % interval on sigma: [{f['lower']:.4f}, {f['upper']:.4f}] x s_p; "
          f"one-sided 95 % upper bound {f['upper_onesided']:.4f} x s_p.")
    for head, body in (
        (GAINS_TABLE_HEAD, gains_table_rows(results)),
        (INTERVALS_TABLE_HEAD, intervals_table_rows(results)),
        (ENDPOINT_TABLE_HEAD, endpoint_table_rows(results)),
        (SCHEMATIC_TABLE_HEAD, schematic_table_rows(schematic, results)),
    ):
        print()
        print(head)
        print("\n".join(body))
    return 0


if __name__ == "__main__":
    sys.exit(main())
