"""The T1 manifest must pin an attestation by its recorded input hash.

`klt signoff` compares a cited envelope's `content_hash` pin with the
envelope's `provenance.input.content_hash`, not with a hash of the envelope
file. `sim/selftest.sh --quick` does not run that comparison through klt, so
this test covers it without klt or a PDK.
"""
import json
from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]


class TestManifestAttestationPins(unittest.TestCase):
    def test_pins_are_the_envelopes_recorded_input_hashes(self):
        manifest = json.loads((REPO / "manifests/sky130-comparator.json").read_text())
        for item in ("9", "10"):
            with self.subTest(item=item):
                citation = manifest["evidence"][item]
                envelope = json.loads((REPO / citation["file"]).read_text())
                self.assertEqual(citation["content_hash"],
                                 envelope["provenance"]["input"]["content_hash"])


if __name__ == "__main__":
    unittest.main()
