"""Replay the archived fs/125 °C injection waveform with and without common mode."""
import csv
from pathlib import Path
import sys
import tempfile

BENCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BENCH))
import noise_tran as nt
import _shared


def main():
    _shared.set_dut_provenance("extracted")
    info = nt.pdk.resolve_or_raise()
    with Path(__file__).with_name("fs125-noise-control-20261204.csv").open() as data:
        knots = [{key: float(value) for key, value in row.items()} for row in csv.DictReader(data)]
    with tempfile.TemporaryDirectory() as tmp:
        # Optional argv[1]: a new directory that keeps the decks and waveforms.
        root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(tmp)
        root.mkdir(parents=True, exist_ok=True)
        # Optional argv[2]: run only that variant (the two decks are independent).
        for name, project in (("original", False), ("projected", True)):
            if len(sys.argv) > 2 and name != sys.argv[2]:
                continue
            deck = nt._noise_tran_pickoff_deck(info, "fs", 125, 0, 10000, 1, 1, name,
                                               differential_only=project)
            for source, pair, sign, bias in (("Vinp", "input", 1, nt.VCM), ("Vinn", "input", -1, nt.VCM),
                                             ("Vstp", "gate", 1, 0), ("Vstn", "gate", -1, 0)):
                line = next(s for s in deck.splitlines() if s.startswith(source + " "))
                values = []
                for knot in knots:
                    mv = knot[f"{pair}_cm_mV"] + sign * knot[f"{pair}_diff_mV"] / 2
                    values.append(f"{knot['time_ns']:g}n {bias + mv / 1000:.13g}")
                deck = deck.replace(line, line.split(" dc ")[0] + " PWL(\n+ " + "\n+ ".join(values) + " )")
            log = _shared._run(deck, root, name)
            if len(sys.argv) > 1:
                (root / f"{name}.spice").write_text(deck)
                (root / f"{name}.log").write_text(log)
            print(f"{name}: differential output pick-off {1000 * nt._pickoff_value(root / (name + '.csv')):.5f} mV")


if __name__ == "__main__":
    main()
