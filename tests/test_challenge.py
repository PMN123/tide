"""Contract and coherence checks for the independent synthetic challenge."""

import math
import random
import unittest
from collections import Counter

from tide.challenge import generate


class ChallengeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = generate()

    def test_repeatable_and_isolated(self):
        state = random.getstate()
        other = generate(9823)
        self.assertEqual(other, self.rows)
        self.assertIsNot(other[0], self.rows[0])
        self.assertNotEqual(self.rows, generate(9824))
        self.assertEqual(random.getstate(), state)

    def test_contract(self):
        fields = set(
            "study_id question_id era domain estimand direction intensity months "
            "unit scale truth estimate se resolved".split()
        )
        limits = {"SD": (1, 1), "pp": (30, 50), "fraction": (0.30, 0.50), "USD": (100, 1000)}
        self.assertEqual({r["unit"] for r in self.rows}, set(limits))
        self.assertEqual({r["resolved"] for r in self.rows}, {True, False})
        self.assertEqual(len({r["question_id"] for r in self.rows}), len(self.rows))
        for row in self.rows:
            self.assertEqual(set(row), fields)
            self.assertRegex(row["study_id"], r"^SYN-X-[0-9]+$")
            self.assertRegex(row["question_id"], row["study_id"] + r"::Q[0-9]+$")
            self.assertEqual(row["era"], 5)
            self.assertIn(row["domain"], ("learning", "work", "health", "civic"))
            self.assertIn(row["direction"], (-1, 1))
            self.assertIn(row["intensity"], ("light", "standard", "intensive"))
            self.assertIn(row["months"], range(1, 37))
            self.assertIsInstance(row["resolved"], bool)
            lo, hi = limits[row["unit"]]
            self.assertTrue(lo <= row["scale"] <= hi)
            self.assertGreater(row["se"], 0)
            for key in ("truth", "estimate", "se", "scale"):
                self.assertTrue(math.isfinite(row[key]))

    def test_studies_and_correlated_contrasts(self):
        counts = Counter(r["study_id"] for r in self.rows)
        self.assertGreaterEqual(len(counts), 75)
        self.assertGreaterEqual(min(counts.values()), 3)
        self.assertGreater(max(counts.values()), 10 * min(counts.values()))
        for i in range(0, len(self.rows), 3):
            main, subgroup, gap = self.rows[i:i + 3]
            for row, kind in zip((main, subgroup, gap), ("main", "subgroup", "interaction")):
                self.assertEqual(row["estimand"], kind)
                for field in ("study_id", "domain", "direction", "intensity", "months", "unit", "scale"):
                    self.assertEqual(main[field], row[field])
            share = (main["se"] / subgroup["se"]) ** 2
            self.assertTrue(0 < share < 1)
            self.assertAlmostEqual(gap["se"], main["se"] / math.sqrt(share * (1 - share)))
            for key in ("estimate", "truth"):
                self.assertAlmostEqual(subgroup[key], main[key] + (1 - share) * gap[key])


if __name__ == "__main__":
    unittest.main()
