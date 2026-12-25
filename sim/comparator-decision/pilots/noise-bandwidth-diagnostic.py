"""DR-013 diagnostic: balanced AC noise of the extracted preamp vs. upper band edge.

Runs one deck per (corner, edge) and writes each deck and raw ngspice log to
the directory given as argv[1], which must not already exist.
"""
from pathlib import Path
import sys

BENCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BENCH))
import noise
import _shared

EDGES_HZ = (250e6, 1e9, 4e9, 16e9)
POINTS = [("ff", edge) for edge in EDGES_HZ] + [("fs", 1e9)]


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True)
    _shared.set_dut_provenance("extracted")
    info = noise.pdk.resolve_or_raise()
    for corner, edge in POINTS:
        noise.NOISE_FSTOP_HZ = edge
        deck = noise._noise_deck(info, corner, 125)
        name = f"{corner}-125-{edge / 1e6:g}MHz"
        log = _shared._run(deck, out, name)
        (out / f"{name}.spice").write_text(deck)
        (out / f"{name}.log").write_text(log)
        keys = ("gain_at_fstart =", "inoise_total =", "onoise_total =")
        print(name, *[s.strip() for s in log.splitlines() if s.strip().startswith(keys)])


if __name__ == "__main__":
    main()
