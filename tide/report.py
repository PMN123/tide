"""Render an offline, self-contained comparison of complete and visible results."""

import json
import math
from pathlib import Path

from . import challenge, stepped, worlds

SCENARIOS = {"selection": challenge, "rollout": worlds, "enrollment": stepped}
CONTRASTS = ("main", "subgroup", "interaction")


def samples(rows):
    """Keep only two sorted sets of absolute ratios per contrast.

    The browser never needs an identifier, domain, outcome, or latent truth.
    Two lists per contrast let the complete view include every row exactly once.
    """
    result = {key: {"reported": [], "missing": []} for key in CONTRASTS}
    for row in rows:
        se = row["se"]
        if se <= 0 or not math.isfinite(se) or not math.isfinite(row["estimate"]):
            raise ValueError("Expected a finite estimate and a positive finite standard error")
        ratio = abs(row["estimate"]) / se
        if not math.isfinite(ratio) or type(row["resolved"]) is not bool:
            raise ValueError("Expected a finite ratio and a boolean reporting flag")
        status = "reported" if row["resolved"] else "missing"
        result[row["estimand"]][status].append(ratio)
    for groups in result.values():
        for values in groups.values():
            values.sort()
    return result


def build(seed):
    """Produce a single HTML document from built-in simulations and a fixed template."""
    if type(seed) is not int or not 0 <= seed <= 2**32 - 1:
        raise ValueError("Choose a seed between 0 and 4294967295")
    scenarios = {}
    for name, model in SCENARIOS.items():
        rows = model.generate(seed)
        scenarios[name] = {
            "studies": len({row["study_id"] for row in rows}),
            "groups": samples(rows),
        }
    payload = json.dumps({"seed": seed, "scenarios": scenarios},
                         separators=(",", ":"), allow_nan=False)
    template = Path(__file__).with_name("view.html").read_text(encoding="utf-8")
    if template.count("__TIDE_DATA__") != 1:
        raise ValueError("Missing or ambiguous data placeholder")
    return template.replace("__TIDE_DATA__", payload.replace("<", r"\u003c"))
