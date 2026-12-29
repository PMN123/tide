"""A synthetic era of early access versus delayed rollout.

All programs are eventually available in both arms. The nominal direction
describes what the program is intended to do. It does not reveal the actual
contrast at a visit. Impacts ramp up with exposure and can then dissipate.
When controls catch up, earlier access can look ineffective or even harmful.
A lower-access stratum enrolls slowly, so its contrast can peak later.

Each visit samples new respondents at retained matched pairs of sites.
Persistent site differences correlate waves. For binary endpoints we sample
actual counts and for continuous endpoints we sample group means. Standard
errors are estimated from the realized paired contrasts. Thus the measurement
error and its estimated scale need not be independent.

Reporting depends on logistical capacity, the number of pairs retained and
whether a subgroup table was planned. Capacity also affects take-up. A
missing report is informative even though nobody screens on significance.
Unresolved measurements exist only for simulator diagnostics.

Every parameter and observation here is invented. Equal stratum sizes,
stable site offsets and independent respondent draws simplify the design.
This is an out-of-distribution stress scenario, not empirical evidence.
"""

from math import exp, sqrt
from random import Random
from statistics import fmean, stdev


def _profile(age: int, ramp: float, persistence: float) -> float:
    if age <= 0:
        return 0.0
    return (1 - exp(-age / ramp)) * exp(-age / persistence)


def _measurement(plan: Random, domain: str) -> tuple[str, float, float | None]:
    """Unit, physical units per reference SD, and unexposed binary rate."""
    unit = plan.choice(("pp", "fraction", "SD", "USD" if domain == "work" else "SD"))
    if unit == "SD":
        return unit, 1.0, None
    if unit == "USD":
        return unit, float(plan.randrange(150, 901, 25)), None
    rate = plan.uniform(0.26, 0.74)
    scale = sqrt(rate * (1 - rate)) * (100 if unit == "pp" else 1)
    return unit, scale, rate


def _sample(rng: Random, rate: float | None, shift: float, count: int) -> float:
    """Site-stratum mean, in SD units relative to the control reference."""
    if rate is None:
        return rng.gauss(shift, 1 / sqrt(count))
    reference_sd = sqrt(rate * (1 - rate))
    probability = rate + reference_sd * shift
    # The maximum absolute shift is below 0.40 SD by construction.
    if not 0 < probability < 1:
        raise ValueError("Synthetic binary probability outside support")
    successes = sum(rng.random() < probability for _ in range(count))
    return (successes / count - rate) / reference_sd


def generate(seed: int, *, with_schedule=False) -> list[dict]:
    """Build the deterministic era-8 evaluation world for an integer seed."""
    root = Random(seed)
    plan, uptake, sites, sample, releases = (Random(root.getrandbits(128)) for _ in range(5))
    rows = []
    for number in range(1, 121):
        study_id = f"SYN-W-{seed}-{number}"
        domain = plan.choice(("learning", "health", "work", "civic"))
        intensity = plan.choice(("light", "standard", "intensive"))
        sign = plan.choice((-1, 1))
        unit, scale, rate = _measurement(plan, domain)
        delay = plan.choice((6, 9, 12, 18))
        visits = sorted(plan.sample((1, 3, 6, 9, 12, 18, 24, 30, 36), plan.randint(2, 5)))
        respondents = plan.randint(8, 22)
        pair_count = plan.randint(9, 26)
        capacity = uptake.random()
        amplitude = {"light": 0.15, "standard": 0.23, "intensive": 0.29}[intensity]
        amplitude *= sign * (0.35 + 0.65 * capacity)
        ramp = uptake.uniform(1.0, 5.0)
        lifetime = uptake.choice((5.0, 11.0, 54.0, 180.0))
        attenuation = uptake.uniform(0.40, 0.85)
        offsets = [(sites.uniform(-0.1, 0.1), sites.uniform(-0.1, 0.1))
                   for _ in range(pair_count)]
        tables = releases.random() < 0.35 + 0.55 * capacity
        for wave, months in enumerate(visits):
            # A random order of pairs is fixed at baseline. Lost pairs never return.
            kept = max(4, round(pair_count * (1 - (0.75 - 0.5 * capacity) * months / 36)))
            early = (amplitude * attenuation * _profile(months, 2 * ramp, lifetime),
                     amplitude * _profile(months, ramp, lifetime))
            late = (amplitude * attenuation * _profile(months - delay, 2 * ramp, lifetime),
                    amplitude * _profile(months - delay, ramp, lifetime))
            low, high = early[0] - late[0], early[1] - late[1]
            contrasts = []
            for left, right in offsets[:kept]:
                a, b = (
                    _sample(sample, rate, left + early[g], respondents)
                    - _sample(sample, rate, right + late[g], respondents)
                    for g in (0, 1)
                )
                contrasts.append(((a + b) / 2, a, a - b))

            # Reporting policy is independent of measured impacts given logistics.
            released = kept >= 7 and releases.random() < 0.80 + 0.19 * capacity
            specs = (
                ("main", (low + high) / 2, sign, released),
                ("subgroup", low, sign, released and tables and kept >= 9),
                ("interaction", low - high, -sign, released and tables and kept >= 12),
            )
            for k, (kind, truth, direction, resolved) in enumerate(specs):
                observations = [pair[k] for pair in contrasts]
                se = stdev(observations) / sqrt(kept)
                # If all discrete contrasts tie, retain one count of resolution.
                if se == 0 and rate is not None:
                    se = 1 / (kept * respondents * sqrt(rate * (1 - rate)))
                rows.append({
                    "study_id": study_id,
                    "question_id": f"{study_id}::Q{3 * wave + k + 1}",
                    "era": 8,
                    **({"delay": delay} if with_schedule else {}),
                    "domain": domain,
                    "estimand": kind,
                    "direction": direction,
                    "intensity": intensity,
                    "months": months,
                    "unit": unit,
                    "scale": scale,
                    "truth": truth * scale,
                    "estimate": fmean(observations) * scale,
                    "se": se * scale,
                    "resolved": resolved,
                })
    return rows
