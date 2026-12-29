"""Independent synthetic challenge for a future era, designed without model access.

Each endpoint has three related effects. A trial's implementation quality,
initial response, and subgroup advantage persist across endpoints. Domains
differ in whether impacts build or fade. A minority of rollouts stall or
backfire, and shocks have heavier tails than a Gaussian. Broad measurement
batteries make question weighting quite different from study weighting.

As a second stressor, some entire trials stay unresolved, and larger absolute
test statistics are more likely to be reported. The estimate and standard
error on an unresolved row exist for simulation diagnostics only. They must
never enter features, fitting, calibration or the resolved score.

All distributions, rates, time trends and scales are invented. These are
fictional standardized effects with linear unit conversions, not individual
observations or a generative model of a specific population. Selection acts
on noisy estimates, so even correct marginal noise models may look
miscalibrated conditional on reporting. Keep this scenario out of tuning.
"""

from math import exp, sqrt, tanh
from random import Random


def _shock(rng: Random) -> float:
    # Standardized t with four degrees of freedom. Sum of squares is chi²(4).
    chi2 = sum(rng.gauss(0, 1) ** 2 for _ in range(4))
    return rng.gauss(0, 1) * sqrt(2 / max(chi2, 1e-12))


def _response(domain: str, months: int) -> float:
    if domain == "learning":
        return 0.07 + 0.16 * exp(-months / 16)
    if domain == "work":
        return 0.03 + 0.12 * (1 - exp(-months / 14))
    if domain == "health":
        return 0.12 * (1 - exp(-months / 3)) * exp(-months / 28)
    return 0.015 + 0.09 * exp(-months / 5)


def _unit(plan: Random, domain: str) -> tuple[str, float]:
    units = ["SD", "pp", "fraction"]
    if domain == "work":
        units.append("USD")
    unit = plan.choice(units)
    if unit == "SD":
        return unit, 1.0
    if unit == "USD":
        return unit, float(plan.randint(100, 1000))
    sd_points = plan.uniform(30.0, 50.0)
    return unit, sd_points if unit == "pp" else sd_points / 100


def generate(seed: int = 9823) -> list[dict]:
    """Return a fresh, deterministic list of era-5 rows, without file access."""
    # Changes to the noise or selection mechanism cannot alter the study plan.
    root = Random(seed)
    plan, latent, noise, reporting = (Random(root.getrandbits(128)) for _ in range(4))
    rows = []
    for index in range(1, 121):
        study_id = f"SYN-X-{index:04d}"
        domain = plan.choice(("learning", "work", "health", "civic"))
        intensity = plan.choice(("light", "standard", "standard", "intensive"))
        dose = {"light": 0.52, "standard": 1.0, "intensive": 1.28}[intensity]
        endpoints = plan.choices((1, 2, 4, 10, 32, 80), (40, 27, 16, 10, 5, 2))[0]
        share = plan.uniform(0.18, 0.48)
        precision_scale = plan.uniform(0.025, 0.115)
        delivery = latent.choices((1.0, 0.12, -0.55), (72, 19, 9))[0]
        common = 0.075 * _shock(latent)
        heterogeneity = 0.10 * _shock(latent)
        published = reporting.random() < 0.91
        for endpoint in range(endpoints):
            months = plan.choice((1, 3, 6, 9, 12, 18, 24, 36))
            unit, scale = _unit(plan, domain)
            sign = plan.choice((-1, 1))
            expected = delivery * dose * _response(domain, months)
            main = sign * tanh(expected + common + 0.055 * _shock(latent))
            gap = sign * tanh(0.035 * dose + heterogeneity + 0.095 * _shock(latent))
            subgroup = main + (1 - share) * gap

            # Pool two disjoint group estimates to obtain the main estimate.
            # The subgroup and interaction therefore share measurement error.
            se = precision_scale * plan.uniform(0.8, 1.2)
            se_a, se_b = se / sqrt(share), se / sqrt(1 - share)
            error_a, error_b = noise.gauss(0, se_a), noise.gauss(0, se_b)
            pooled = share * error_a + (1 - share) * error_b
            effects = (
                ("main", main, pooled, se, 0.78),
                ("subgroup", subgroup, error_a, se_a, 0.44),
                ("interaction", gap, error_a - error_b, sqrt(se_a**2 + se_b**2), 0.23),
            )
            for offset, (kind, truth, error, stderr, chance) in enumerate(effects, 1):
                estimate = truth + error
                if abs(estimate) > 1.96 * stderr:
                    chance += 0.32 * (1 - chance)
                reported = reporting.random() < chance
                rows.append({
                    "study_id": study_id,
                    "question_id": f"{study_id}::Q{3 * endpoint + offset:04d}",
                    "era": 5,
                    "domain": domain,
                    "estimand": kind,
                    "direction": sign,
                    "intensity": intensity,
                    "months": months,
                    "unit": unit,
                    "scale": scale,
                    "truth": scale * truth,
                    "estimate": scale * estimate,
                    "se": scale * stderr,
                    "resolved": published and reported,
                })
    return rows
