"""Check every displayed value and exercise failure cases without ML dependencies."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from loss import results as r
from loss.reproduce import BASE, cells


class LossTests(unittest.TestCase):
    def setUp(self):
        self.sequences, self.one, self.two = [r.read(r.PUBLISHED / f) for f in r.FILES]

    def audit(self):
        return r.audit(self.sequences, self.one, self.two)

    def test_chart_and_report(self):
        study = self.audit()
        self.assertEqual((r.PUBLISHED / "data.js").read_text(), r.javascript(study))
        rows = study["records"]
        ref = study["reference"]
        original = [v for _, v, _ in rows]
        self.assertEqual(sum(v < ref for v in original), 72)
        self.assertTrue(all((v < ref) == ("E" in ids[5:]) for ids, v, _ in rows))
        html = (r.PUBLISHED.parents[1] / "loss.html").read_text()
        for value in (ref, original[0], min(original), max(original)):
            self.assertIn(f"{value:.6f}", html)
        for row in self.one + self.two:
            self.assertLess(abs(float(row["proposed"]) - ref), 0.00000024)

    def test_missing_permutation(self):
        self.two[-1] = self.two[0]
        with self.assertRaisesRegex(ValueError, "120 permutations"):
            self.audit()

    def test_wrong_repeated_examples(self):
        self.two[0]["observed"] = "ABCDEABD"
        with self.assertRaisesRegex(ValueError, "padding"):
            self.audit()

    def test_wrong_aggregate(self):
        self.two[0]["original"] = self.two[0]["reference"]
        with self.assertRaisesRegex(ValueError, "Padded mean"):
            self.audit()

    def test_nonfinite(self):
        self.one[10]["proposed"] = "nan"
        with self.assertRaisesRegex(ValueError, "Proposed loss"):
            self.audit()

    def test_unexpected_source_rejected(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / (BASE[1] + ".mdx")).write_text("changed lesson")
            with self.assertRaisesRegex(ValueError, "Unexpected lesson"):
                cells(path, BASE)
