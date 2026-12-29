"""Invariants of the synthetic delayed-rollout scenario."""

from collections import Counter
from math import isfinite
import random
import unittest

from tide.worlds import generate


class RolloutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = generate(311)

    def test_reproducibility(self):
        before = random.getstate()
        self.assertEqual(generate(311), self.rows)
        self.assertNotEqual(generate(312)[0]["truth"], self.rows[0]["truth"])
        self.assertEqual(before, random.getstate())

    def test_schema_and_support(self):
        keys = set(
            "study_id question_id era domain estimand direction intensity months "
            "unit scale truth estimate se resolved".split()
        )
        counts = Counter(r["study_id"] for r in self.rows)
        self.assertTrue(100 <= len(counts) <= 140)
        self.assertLessEqual(len(self.rows), 2500)
        self.assertEqual(len({r["question_id"] for r in self.rows}), len(self.rows))
        scales = {"pp": (30, 50), "fraction": (0.3, 0.5), "SD": (1, 1), "USD": (100, 1000)}
        self.assertEqual({r["unit"] for r in self.rows}, set(scales))
        self.assertEqual({r["resolved"] for r in self.rows}, {True, False})
        for row in self.rows:
            self.assertEqual(set(row), keys)
            self.assertEqual(row["era"], 8)
            self.assertRegex(row["study_id"], r"^SYN-W-311-[0-9]+$")
            self.assertRegex(row["question_id"], "^" + row["study_id"] + r"::Q[0-9]+$")
            self.assertIn(row["domain"], ("learning", "work", "health", "civic"))
            self.assertIn(row["intensity"], ("light", "standard", "intensive"))
            self.assertIn(row["direction"], (-1, 1))
            self.assertIn(row["months"], range(1, 37))
            self.assertIsInstance(row["resolved"], bool)
            lower, upper = scales[row["unit"]]
            self.assertTrue(lower <= row["scale"] <= upper)
            self.assertGreater(row["se"], 0)
            for name in ("estimate", "truth", "se"):
                self.assertTrue(isfinite(row[name]))
            if row["unit"] in ("pp", "fraction"):
                bound = 100 if row["unit"] == "pp" else 1
                if row["estimand"] == "interaction":
                    bound *= 2
                self.assertLessEqual(abs(row["estimate"]), bound + 1e-12)
                self.assertLessEqual(abs(row["truth"]), bound)

    def test_early_and_late_contrasts(self):
        self.assertTrue(any(
            r["estimand"] == "main" and r["truth"] * r["direction"] < 0 for r in self.rows
        ))
        for start in range(0, len(self.rows), 3):
            main, low, gap = self.rows[start:start + 3]
            self.assertEqual([main["estimand"], low["estimand"], gap["estimand"]],
                             ["main", "subgroup", "interaction"])
            for field in ("study_id", "months", "domain", "unit", "scale", "intensity"):
                self.assertEqual(main[field], low[field])
                self.assertEqual(main[field], gap[field])
            if main["months"] <= 6:
                self.assertGreater(main["truth"] * main["direction"], 0)
            for field in ("estimate", "truth"):
                self.assertAlmostEqual(gap[field], 2 * (low[field] - main[field]))
            if gap["resolved"]:
                self.assertTrue(low["resolved"])
            if low["resolved"]:
                self.assertTrue(main["resolved"])
