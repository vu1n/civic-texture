"""County presidential election trends.

MVP: deterministic *mock* margins seeded from FIPS, correlated with the (mock) demographics
so politics/texture scatterplots show structure. Real returns ingestion is stubbed for
Phase 3. Do not cite mock fields.
"""
from __future__ import annotations

import random

from . import config

YEARS = [2000, 2004, 2008, 2012, 2016, 2020, 2024]


def _rng(fips: str, seed: int) -> random.Random:
    return random.Random((seed + 7) ^ (int(fips) * 40_503 & 0xFFFFFFFF))


def shift_label(margin_2024: float, change_2012_2024: float) -> str:
    if margin_2024 > 10 and abs(change_2012_2024) < 5:
        return "blue_stable"
    if margin_2024 < -10 and abs(change_2012_2024) < 5:
        return "red_stable"
    if change_2012_2024 >= 10:
        return "blue_shifting"
    if change_2012_2024 <= -10:
        return "red_shifting"
    if abs(margin_2024) < 5:
        return "swing"
    return "mixed"


def generate_mock_elections(fips: str, demo: dict, seed: int = config.SampleConfig.seed) -> dict:
    """Mock dem-margin series + derived trend/label for one county."""
    r = _rng(fips, seed)
    urban = demo.get("_urban", 0.4)
    edu = demo.get("college_attainment_rate", 0.25)
    renter = demo.get("renter_share", 0.35)

    # Baseline lean: urban/educated/renter -> more Democratic. Range roughly [-45, +45].
    base = (-30 + 70 * (0.45 * urban + 0.35 * edu + 0.20 * renter)) + r.gauss(0, 8)
    # National trend per cycle + county-specific drift (urban left, rural right post-2012).
    drift = (urban - 0.45) * 2.2 + r.gauss(0, 1.2)

    margins: dict[str, float] = {}
    val = base + r.gauss(0, 4)
    for i, yr in enumerate(YEARS):
        cycle = (i - 3) * drift + r.gauss(0, 2.5)
        val = max(-95, min(95, base + cycle))
        margins[f"dem_margin_{yr}"] = round(val, 1)

    m24 = margins["dem_margin_2024"]
    change_12_24 = round(m24 - margins["dem_margin_2012"], 1)
    change_16_24 = round(m24 - margins["dem_margin_2016"], 1)
    # Simple slope: (last - first) / span.
    slope = round((m24 - margins["dem_margin_2000"]) / (YEARS[-1] - YEARS[0]) * 4, 2)

    return {
        **margins,
        "dem_margin_change_2012_2024": change_12_24,
        "dem_margin_change_2016_2024": change_16_24,
        "dem_margin_slope_2000_2024": slope,
        "political_shift_label": shift_label(m24, change_12_24),
    }


def ingest_elections_real(*_args, **_kwargs):  # pragma: no cover - Phase 3
    """TODO(Phase 3): load county presidential returns 2000–2024.

    Source: MIT Election Data + Science Lab `countypres_2000-2024` (CSV/Dataverse) or the
    Harvard Dataverse mirror. Place the CSV in data/raw/ and parse two-party margins per
    cycle, then compute changes/slope/label with shift_label(). Join on FIPS.
    """
    raise NotImplementedError("Real election ingestion is a Phase 3 task; build_sample uses mock data.")
