"""Checks for the delayed-start event-time simulation only."""

from collections import defaultdict
from math import isfinite
import random
import unittest

from tide.stepped import _panel, generate


class SteppedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = generate(710)

    def test_deterministic_isolated(self):
        state = random.getstate()
        self.assertEqual(generate(710), self.rows)
        self.assertNotEqual(generate(711)[0]["truth"], self.rows[0]["truth"])
        self.assertEqual(random.getstate(), state)

    def test_schema_and_study_design(self):
        keys = set(
            "study_id question_id era domain estimand direction intensity months delay "
            "unit scale truth estimate se resolved".split()
        )
        bounds = {"SD": (1, 1), "USD": (100, 1000), "pp": (30, 50), "fraction": (0.30, 0.50)}
        self.assertLessEqual(len(self.rows), 1600)
        self.assertEqual(len({r["question_id"] for r in self.rows}), len(self.rows))
        self.assertEqual({r["unit"] for r in self.rows}, set(bounds))
        groups = defaultdict(list)
        for r in self.rows:
            groups[r["study_id"]].append(r)
            self.assertEqual(set(r), keys)
            self.assertEqual(r["era"], 9)
            self.assertRegex(r["study_id"], r"^SYN-S-710-[0-9]+$")
            self.assertRegex(r["question_id"], "^" + r["study_id"] + r"::Q[0-9]+$")
            self.assertIn(r["domain"], ("learning", "work", "health", "civic"))
            self.assertIn(r["intensity"], ("light", "standard", "intensive"))
            self.assertIn(r["direction"], (-1, 1))
            self.assertIsInstance(r["resolved"], bool)
            for key in ("months", "delay"):
                self.assertIsInstance(r[key], int)
                self.assertIn(r[key], range(1, 37))
            lo, hi = bounds[r["unit"]]
            self.assertTrue(lo <= r["scale"] <= hi)
            self.assertTrue(all(isfinite(r[k]) for k in ("estimate", "truth", "se")))
            self.assertGreater(r["se"], 0)
            if r["months"] <= r["delay"]:
                self.assertGreater(r["direction"] * r["truth"], 0)
        self.assertGreaterEqual(len(groups), 90)
        self.assertEqual({any(r["resolved"] for r in g) for g in groups.values()}, {True, False})
        for g in groups.values():
            delay = g[0]["delay"]
            self.assertEqual({r["delay"] for r in g}, {delay})
            self.assertEqual({r["months"] <= delay for r in g}, {True, False})
            for estimand in ("main", "subgroup", "interaction"):
                self.assertEqual(len({r["direction"] for r in g if r["estimand"] == estimand}), 1)

    def test_stratum_algebra(self):
        for start in range(0, len(self.rows), 3):
            main, focal, gap = self.rows[start:start + 3]
            self.assertEqual([main["estimand"], focal["estimand"], gap["estimand"]],
                             ["main", "subgroup", "interaction"])
            for field in ("truth", "estimate"):
                self.assertAlmostEqual(main[field], focal[field] - 2 * gap[field] / 3)
            other_var = gap["se"]**2 - focal["se"]**2
            self.assertGreater(other_var, 0)
            self.assertAlmostEqual(main["se"]**2, (focal["se"]**2 + 4 * other_var) / 9)

    def test_event_moments_and_delay_boundary(self):
        # Two months with hazard 1/2 yield 0, 1, 2 months of participation
        # with probabilities 1/4, 1/4, 1/2 respectively.
        flow = _panel(random.Random(1), 50, 0, 0.5, 0, 0, 2, [1, 1], [2], False, 1)
        self.assertAlmostEqual(flow[2][0], 0.625)
        self.assertAlmostEqual(flow[2][2], (0.6875 / 4 + 0.8**2) / 50)
        delayed = _panel(random.Random(2), 50, 0, 0, 0.5, 1, 1, [1, 1, 1], [1, 2, 3], True, 1)
        self.assertEqual([delayed[m][0] for m in (1, 2, 3)], [0, 0.5, 0.5])
        self.assertEqual(delayed[2], delayed[3])
