"""County demographics.

MVP: deterministic *mock* demographics seeded from FIPS so scatterplots show plausible,
internally-correlated structure. Real ACS ingestion is stubbed for Phase 3 and is OFF by
default so the build never depends on an API key. Do not cite mock fields.
"""
from __future__ import annotations

import math
import random

from . import config


def _rng(fips: str, seed: int) -> random.Random:
    return random.Random(seed ^ (int(fips) * 2_654_435_761 & 0xFFFFFFFF))


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def generate_mock_demographics(
    fips: str, seed: int = config.SampleConfig.seed, urban_hint: float | None = None
) -> dict:
    """Plausible, correlated mock demographics for one county (deterministic by FIPS).

    `urban_hint` (0–1, e.g. the county's law-count percentile) anchors the urbanicity latent to
    real signal so big-code metros read as large/urban instead of random. Still mock — flagged.
    """
    r = _rng(fips, seed)
    base = _clamp(r.betavariate(2, 3) + r.gauss(0, 0.08))  # urbanicity latent
    urban = _clamp(0.58 * urban_hint + 0.42 * base) if urban_hint is not None else base
    edu = _clamp(0.12 + 0.45 * urban + r.gauss(0, 0.07))
    income_factor = _clamp(0.5 * edu + 0.4 * urban + r.gauss(0, 0.08))
    # Heavy-tailed so the range spans rural (~1k) to major metro (~several million).
    population = int(max(700, math.exp(8.2 + 6.0 * urban + r.gauss(0, 0.85))))

    median_income = round(32_000 + 78_000 * income_factor + r.gauss(0, 4_000))
    poverty_rate = round(_clamp(0.22 - 0.18 * income_factor + r.gauss(0, 0.03), 0.02, 0.45), 3)
    renter_share = round(_clamp(0.16 + 0.5 * urban + r.gauss(0, 0.06)), 3)
    homeowner_share = round(1 - renter_share, 3)
    median_home_value = round(95_000 + 820_000 * (0.6 * urban + 0.5 * income_factor)
                              + r.gauss(0, 25_000))
    median_rent = round(median_home_value / 230 + 350 + r.gauss(0, 80))
    foreign_born_share = round(_clamp(0.01 + 0.22 * urban * r.random() + r.gauss(0, 0.02), 0, 0.45), 3)

    # Race/ethnicity shares -> normalize to 1.
    w = max(0.05, 0.75 - 0.35 * urban + r.gauss(0, 0.12))
    b = max(0.0, 0.12 * r.random() + 0.10 * (1 - urban) * r.random())
    h = max(0.0, foreign_born_share * 1.4 + 0.10 * r.random())
    a = max(0.0, 0.10 * urban * r.random())
    other = max(0.0, 0.05 * r.random())
    tot = w + b + h + a + other
    white, black, hispanic, asian = (round(x / tot, 3) for x in (w, b, h, a))

    under_18 = round(_clamp(0.27 - 0.06 * urban + r.gauss(0, 0.03), 0.12, 0.34), 3)
    over_65 = round(_clamp(0.13 + 0.08 * (1 - urban) + r.gauss(0, 0.03), 0.07, 0.34), 3)

    return {
        "population": population,
        "median_income": median_income,
        "poverty_rate": poverty_rate,
        "college_attainment_rate": round(edu, 3),
        "renter_share": renter_share,
        "homeowner_share": homeowner_share,
        "median_home_value": int(median_home_value),
        "median_rent": int(median_rent),
        "foreign_born_share": foreign_born_share,
        "white_share": white,
        "black_share": black,
        "hispanic_share": hispanic,
        "asian_share": asian,
        "under_18_share": under_18,
        "over_65_share": over_65,
        # latent passed forward so elections/power stay consistent with the same county.
        "_urban": round(urban, 4),
        "_income_factor": round(income_factor, 4),
    }


def ingest_acs_real(*_args, **_kwargs):  # pragma: no cover - Phase 3
    """TODO(Phase 3): pull county ACS 5-year estimates from the Census API.

    Endpoint: https://api.census.gov/data/<year>/acs/acs5 (keyless for light use; set
    CENSUS_API_KEY for volume). Map B01003 (pop), B19013 (median income), B25003 (tenure),
    B02001/B03003 (race/ethnicity), B05002 (foreign born), B15003 (education), B25077/B25064
    (home value/rent). Join on GEOID == county_fips.
    """
    raise NotImplementedError("Real ACS ingestion is a Phase 3 task; build_sample uses mock data.")
