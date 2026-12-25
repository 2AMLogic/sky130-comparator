"""DR-013 diagnostic: noise-free signed pick-offs at extracted fs/125 C.

argv[1] is the output directory; the remaining arguments are signed inputs
in mV. Each input leaves its deck and raw ngspice log there.
"""
from pathlib import Path
import sys

BENCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BENCH))
import noise_tran as nt
import _shared


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    _shared.set_dut_provenance("extracted")
    info = nt.pdk.resolve_or_raise()
    for text in sys.argv[2:]:
        mv = float(text)
        name = f"gaincal_{mv}mV"
        deck = nt._pickoff_deck(info, "fs", 125, mv, name)
        (out / f"{name}.spice").write_text(deck)
        log = _shared._run(deck, out, name)
        (out / f"{name}.log").write_text(log)
        print(f"{mv:+g} mV: pick-off {1000 * nt._pickoff_value(out / (name + '.csv')):.5f} mV", flush=True)


if __name__ == "__main__":
    main()
