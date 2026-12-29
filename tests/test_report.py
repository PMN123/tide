"""Regression checks for the portable report and its command-line interface."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tide.report import build, samples

ROOT = Path(__file__).resolve().parents[1]


def payload(html):
    return json.loads(html.split('<script type="application/json" id="data">')[1].split('</script>')[0])


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = build(710)
        cls.data = payload(cls.document)

    def test_published_preview_reproduces(self):
        self.assertEqual(self.document, (ROOT / "demo/Tide.html").read_text(encoding="utf-8"))
        self.assertEqual(self.data["seed"], 710)
        self.assertNotIn("SYN-", self.document)
        self.assertNotIn("__TIDE_DATA__", self.document)

    def test_seed_710_counts(self):
        expected = {
            "selection": (120, 1998, 418, 905, 248),
            "rollout": (120, 1275, 128, 704, 79),
            "enrollment": (108, 981, 129, 552, 90),
        }
        self.assertEqual(set(self.data["scenarios"]), set(expected))
        for name, scenario in self.data["scenarios"].items():
            groups = scenario["groups"].values()
            visible = [v for group in groups for v in group["reported"]]
            complete = visible + [v for group in groups for v in group["missing"]]
            actual = (scenario["studies"], len(complete), sum(v > 1.96 for v in complete),
                      len(visible), sum(v > 1.96 for v in visible))
            self.assertEqual(actual, expected[name], name)

    def test_sign_symmetry_and_no_hidden_fields(self):
        row = dict(estimand="main", estimate=-3, se=2, resolved=True, truth=2000)
        result = samples([row, dict(row, estimate=3, resolved=False)])
        self.assertEqual(result["main"], {"reported": [1.5], "missing": [1.5]})
        self.assertEqual(result["interaction"], {"reported": [], "missing": []})
        self.assertEqual(samples([])["main"], {"reported": [], "missing": []})

    def test_invalid_measurements(self):
        row = dict(estimand="subgroup", estimate=0.12, se=0.03, resolved=True)
        for key, value in (("se", 0), ("se", -1), ("se", float("nan")),
                           ("estimate", float("inf")), ("resolved", 1)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                samples([dict(row, **{key: value})])

    def test_new_seed_and_validation(self):
        for seed in (0, 2**32 - 1):
            result = payload(build(seed))
            self.assertEqual(result["seed"], seed)
            self.assertNotEqual(self.data["scenarios"], result["scenarios"])
        for seed in (-1, 2**32, 1.0, True, "4"):
            with self.assertRaises(ValueError):
                build(seed)

    def test_cli_writes_exclusively(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "two words.html")
            def invoke(*args):
                return subprocess.run([sys.executable, "-B", "-m", "tide", *args],
                                      capture_output=True, text=True, cwd=ROOT)
            ok = invoke("--out", path)
            self.assertEqual(ok.returncode, 0, ok.stderr)
            created = path.read_bytes()
            self.assertEqual(created.decode("utf-8"), self.document)
            refused = invoke("--out", path, "--seed", "2")
            self.assertEqual(refused.returncode, 2)
            self.assertIn("already exists", refused.stderr)
            self.assertEqual(path.read_bytes(), created)
            invalid = path.with_suffix(".txt")
            self.assertEqual(invoke("--out", invalid).returncode, 2)
            self.assertFalse(invalid.exists())
            other = Path(folder, "other.html")
            self.assertEqual(invoke("--seed", "-1", "--out", other).returncode, 2)
            self.assertFalse(other.exists())
