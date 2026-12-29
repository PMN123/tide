"""Synthetic era 9: randomized enrollment drives for an irreversible transition.

Imagine completing a credential, enrolling for a benefit or getting a first
appointment. People may transition spontaneously. A short drive offers an
additional chance each month, only to people who have not yet transitioned.
Its start is randomized to time zero versus a known delay. Both arms share
calendar shocks. The delayed drive can use better logistics, or it may lose
resources. After a drive ends, the remaining untreated pool keeps shrinking.

Binary questions ask about uptake by a visit. Continuous questions measure a
flow of benefits averaged over all elapsed months, plus independent noise.
Even if both arms eventually achieve identical uptake, their accrued benefits
can differ. Nominal signs describe initial access versus no drive. The focal
stratum is either prioritized or harder to reach, assigned before any shocks.

Synthetic individual transition times are reused across all visits. Sampling
errors therefore propagate through the panel. The reported SE is the exact
design SD conditional on the simulated population law, an idealization. Some
administrative files never arrive. Other files omit visits or subgroup tables
according to decisions made independently of realized treatment estimates.
All quantities are invented. No real participant or trial is represented.
"""

from bisect import bisect_right
from math import sqrt
from random import Random


def _panel(
    draws: Random, n: int, initial: float, natural: float, access: float,
    start: int, duration: int, calendar: list[float], visits: list[int],
    binary: bool, reward: float,
) -> dict[int, tuple[float, float, float]]:
    """Return population mean, panel mean and variance of that mean by visit."""
    # One uniform rank per person generates the first event under an increasing CDF.
    ranks = sorted(draws.random() for _ in range(n))
    cdf = initial
    expected_months = second_moment = 0.0
    total_months = 0
    snapshots = {}
    for month, capacity in enumerate(calendar, 1):
        boosted = access * capacity if start < month <= start + duration else 0.0
        hazard = 1 - (1 - natural) * (1 - boosted)
        cdf += (1 - cdf) * hazard
        enrolled = bisect_right(ranks, cdf)
        total_months += enrolled
        # Prior enrolled months are nonzero only if still enrolled this month.
        second_moment += 2 * expected_months + cdf
        expected_months += cdf
        if month not in visits:
            continue
        if binary:
            snapshots[month] = (cdf, enrolled / n, cdf * (1 - cdf) / n)
        else:
            factor = reward / month
            signal_var = factor**2 * max(0.0, second_moment - expected_months**2)
            snapshots[month] = (
                factor * expected_months,
                factor * total_months / n + draws.gauss(0, 0.8 / sqrt(n)),
                (signal_var + 0.8**2) / n,
            )
    return snapshots


def generate(seed: int, *, ensure_coverage=True) -> list[dict]:
    """Return new staggered-start studies without reading files or global state."""
    root = Random(seed)
    plan, process, draws, release = (Random(root.getrandbits(128)) for _ in range(4))
    # First evaluation preceded a generator QA change. Preserve those exact
    # draws by switching off reserved examples for the initial experiment.
    coverage, archived, pending = {}, None, None
    if ensure_coverage:
        coverage = dict(zip(root.sample(range(1, 109), 4), ("pp", "fraction", "SD", "USD")))
        archived, pending = root.sample(range(1, 109), 2)
    rows = []
    for number in range(1, 109):
        study_id = f"SYN-S-{seed}-{number}"
        domain = plan.choice(("learning", "work", "health", "civic"))
        intensity = plan.choice(("light", "standard", "intensive"))
        unit = plan.choice(("pp", "fraction", "SD", "USD" if domain == "work" else "SD"))
        if number in coverage:
            unit = coverage[number]
            if unit == "USD":
                domain = "work"
        sign = plan.choice((-1, 1))
        priority = plan.choice((-1, 1))
        delay = plan.choice((2, 4, 6, 9, 12, 18, 24))
        months = [plan.randint(1, delay), plan.randint(delay + 1, 36)]
        extra = [v for v in range(1, 37) if v not in months]
        visits = sorted(months + plan.sample(extra, plan.randint(0, 2)))
        stratum_size = plan.randint(40, 220)
        binary = unit in ("pp", "fraction")
        initial = plan.uniform(0.14, 0.65)
        multiplier = 100.0 if unit == "pp" else 1.0
        if binary:
            scale = multiplier * sqrt(initial * (1 - initial))
        else:
            scale = float(plan.randrange(100, 1001, 50)) if unit == "USD" else 1.0
            multiplier = scale

        # Administrative loss happens before sampling. Entire studies can vanish.
        available = release.random() < 0.88
        tables = release.random() < 0.68
        cutoff = release.choice((18, 24, 36, 36))
        if number == archived:
            available, cutoff = True, 36
        elif number == pending:
            available = False
        natural = process.uniform(0.008, 0.075)
        reward = process.uniform(0.45, 1.35)
        duration = process.choice((1, 2, 3))
        reach = {"light": 0.055, "standard": 0.105, "intensive": 0.16}[intensity]
        reach *= process.uniform(0.55, 1.25)
        late_ratio = process.uniform(0.65, 1.65)
        calendar = [process.choice((0.4, 0.9, 1.0, 1.25)) for _ in range(36)]
        groups = []
        # One third of each randomized arm is in the focal stratum.
        for n, access in ((stratum_size, reach * (1 + priority * 0.45)),
                          (2 * stratum_size, reach)):
            early = _panel(draws, n, initial, natural, access, 0, duration,
                           calendar, visits, binary, reward)
            late = _panel(draws, n, initial, natural, access * late_ratio, delay,
                          duration, calendar, visits, binary, reward)
            groups.append({
                m: (early[m][0] - late[m][0], early[m][1] - late[m][1],
                    early[m][2] + late[m][2])
                for m in visits
            })

        for wave, m in enumerate(visits):
            a, b = groups[0][m], groups[1][m]
            reported = available and m <= cutoff
            specs = (
                ("main", 1 / 3, 2 / 3, sign, reported),
                ("subgroup", 1, 0, sign, reported and tables),
                ("interaction", 1, -1, sign * priority, reported and tables),
            )
            for offset, (estimand, wa, wb, direction, resolved) in enumerate(specs, 1):
                rows.append({
                    "study_id": study_id,
                    "question_id": f"{study_id}::Q{3 * wave + offset}",
                    "era": 9,
                    "delay": delay,
                    "domain": domain,
                    "estimand": estimand,
                    "direction": direction,
                    "intensity": intensity,
                    "months": m,
                    "unit": unit,
                    "scale": scale,
                    "truth": sign * multiplier * (wa * a[0] + wb * b[0]),
                    "estimate": sign * multiplier * (wa * a[1] + wb * b[1]),
                    "se": multiplier * sqrt(wa**2 * a[2] + wb**2 * b[2]),
                    "resolved": resolved,
                })
    return rows
