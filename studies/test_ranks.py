import csv
import unittest
from pathlib import Path
from ranks import category, ndcg, summarize


class Scoring(unittest.TestCase):
    def test_cutoff_is_inclusive(self):
        self.assertGreater(ndcg(10), 0)
        self.assertEqual(ndcg(11), 0)
        row = ("q", "p", 1, 1, 186, 14)
        self.assertEqual(category(row, 10), "below")
        self.assertEqual(category(row, 14), "visible")

    def test_count_each_question_once(self):
        row = ("q", "p", 1, 2, 200, 190)
        self.assertEqual(category(row, 10), "visible")
        self.assertEqual(category(("q", "p", 4, 4, 21, 21), 10), "same")

    def test_all_recorded_queries(self):
        table = Path(__file__).resolve().parents[1] / "docs/assets/ranks.csv"
        with table.open(encoding="utf8") as stream:
            rows = list(csv.reader(stream))[1:]
        self.assertEqual(len(set(r[0] for r in rows)), 900)
        self.assertEqual(len(set(r[1] for r in rows)), 488)
        cases = [(r[0], r[1], *map(int, r[2:6])) for r in rows]
        self.assertEqual([category(r, 10) for r in cases], [r[-1] for r in rows])
        self.assertEqual(summarize(cases, 10), dict(visible=292, below=309, same=299))
        self.assertEqual(summarize(cases, 488), dict(visible=601, below=0, same=299))
        self.assertEqual(
            next(r for r in cases if r[0] == "q325"), ("q325", "p179", 1, 1, 186, 14)
        )
