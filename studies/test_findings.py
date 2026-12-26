import csv
import unittest
from collections import defaultdict
from itertools import product

from findings import PAGE, policy_panel


class Reliability(unittest.TestCase):
    def test_paired_thresholds(self):
        with (PAGE.parent / "assets/thresholds.csv").open() as handle:
            records = list(csv.DictReader(handle))
        comparisons = defaultdict(list)
        for r in records:
            key = (r["agent"], r["control"], r["plan"])
            comparisons[key].append(r)
            a, b, gained, lost, both, neither = (
                int(r[k])
                for k in ("standard", "workflow", "gained", "lost", "both", "neither")
            )
            self.assertEqual(a, lost + both)
            self.assertEqual(b, gained + both)
            self.assertEqual(gained + lost + both + neither, 114)
            self.assertEqual(b - a, gained - lost)
        self.assertEqual(len(comparisons), 8)
        for rows in comparisons.values():
            self.assertEqual([int(r["minimum"]) for r in rows], [1, 2, 3, 4])
            for policy in ("standard", "workflow"):
                scores = [int(r[policy]) for r in rows]
                self.assertEqual(scores, sorted(scores, reverse=True))
        rows = comparisons["o4-mini", "solo", "none"]
        # Each success contributes to exactly one more cumulative threshold.
        self.assertEqual(sum(int(r["standard"]) for r in rows), 307)
        self.assertEqual(sum(int(r["workflow"]) for r in rows), 329)
        third = rows[2]
        self.assertEqual(
            [int(third[k]) for k in ("standard", "workflow", "gained", "lost")],
            [78, 78, 4, 4],
        )

    def test_pair_by_id(self):
        rows = []
        for agent, control, plan, policy in product(
            ("o4-mini", "GPT-4.1"),
            ("solo", "shared"),
            ("none", "oracle"),
            ("standard", "workflow"),
        ):
            for task in range(114):
                passes = int(task == int(policy == "standard"))
                rows.append(
                    dict(
                        agent=agent,
                        control=control,
                        plan=plan,
                        policy=policy,
                        task=task,
                        trial_0=passes,
                        trial_1=0,
                        trial_2=0,
                        trial_3=0,
                        passed=passes,
                    )
                )
        # Reverse one policy so alignment by row order gives the wrong answer.
        rows[114:228] = reversed(rows[114:228])
        first = policy_panel(rows)[0]
        self.assertEqual([first[k] for k in ("gained", "lost", "both")], [1, 1, 0])
        with self.assertRaises(ValueError):
            policy_panel(rows + [rows[0]])
        with self.assertRaises(ValueError):
            policy_panel(rows[1:])
        with self.assertRaises(ValueError):
            policy_panel([{**rows[0], "passed": 2}] + rows[1:])
