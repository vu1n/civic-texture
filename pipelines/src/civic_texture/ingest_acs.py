"""County demographics.

Primary: **real ACS 2024 5-year** via the keyless CensusReporter API (no Census API key needed).
Fallback: deterministic mock seeded from FIPS (used only if the fetch fails). Responses are
cached to data/raw/acs_<table>.json so rebuilds don't re-hit the service.
"""
from __future__ import annotations

import json
import math
import random
import time

import httpx

from . import config

CENSUSREPORTER_API = "https://api.censusreporter.org/1.0/data/show/latest"
# ACS tables we read; one call each for all counties (geo_ids=050|01000US).
ACS_TABLES = [
    "B01003",  # total population
    "B19013",  # median household income
    "B17001",  # poverty status
    "B15003",  # educational attainment (25+)
    "B25003",  # tenure (owner/renter)
    "B25077",  # median home value
    "B25064",  # median gross rent
    "B05002",  # place of birth (foreign born)
    "B03002",  # Hispanic or Latino by race
    "B05003",  # sex by age by citizenship (real VAP + CVAP)
    "B01001",  # sex by age (for 65+ share)
]


# ---------------------------------------------------------------- real (CensusReporter)
def _fetch_table(client: httpx.Client, table: str) -> dict[str, dict]:
    cache = config.RAW / f"acs_{table}.json"
    if cache.exists() and cache.stat().st_size > 200:
        return json.loads(cache.read_text())
    r = client.get(CENSUSREPORTER_API,
                   params={"table_ids": table, "geo_ids": "050|01000US"}, timeout=180)
    r.raise_for_status()
    data = r.json().get("data", {})
    out: dict[str, dict] = {}
    for geoid, tabs in data.items():  # geoid like "05000US06037"
        fips = geoid.split("US")[-1]
        out[fips] = tabs.get(table, {}).get("estimate", {}) or {}
    cache.write_text(json.dumps(out))
    return out


def fetch_acs() -> dict[str, dict]:
    """Return {county_fips: {colid: estimate}} merged across ACS_TABLES (cached)."""
    merged: dict[str, dict] = {}
    with httpx.Client(timeout=180) as client:
        for i, table in enumerate(ACS_TABLES):
            tbl = _fetch_table(client, table)
            for fips, est in tbl.items():
                merged.setdefault(fips, {}).update(est)
            print(f"      ACS {table}: {len(tbl)} counties")
            if i < len(ACS_TABLES) - 1:
                time.sleep(0.4)  # be polite to a community service
    return merged


def _num(v) -> float | None:
    # Census uses large negative sentinels (e.g. -666666666) for "not available".
    if isinstance(v, (int, float)) and v > -1e8:
        return float(v)
    return None


def _s(est: dict, col: str) -> float:
    v = _num(est.get(col))
    return v if v is not None else 0.0


def _ratio(num: float, den: float) -> float | None:
    return round(num / den, 4) if den else None


def real_demographics(fips: str, est: dict | None) -> dict | None:
    """Map ACS estimate columns to the demographics record. None if no population."""
    if not est:
        return None
    pop = _num(est.get("B01003001"))
    if pop is None or pop <= 0:
        return None

    edu_tot = _s(est, "B15003001")
    college = _s(est, "B15003022") + _s(est, "B15003023") + _s(est, "B15003024") + _s(est, "B15003025")
    ten_tot = _s(est, "B25003001")
    age_tot = _s(est, "B01001001") or pop
    under18 = (_s(est, "B01001003") + _s(est, "B01001004") + _s(est, "B01001005") + _s(est, "B01001006")
               + _s(est, "B01001027") + _s(est, "B01001028") + _s(est, "B01001029") + _s(est, "B01001030"))
    over65 = (_s(est, "B01001020") + _s(est, "B01001021") + _s(est, "B01001022") + _s(est, "B01001023")
              + _s(est, "B01001024") + _s(est, "B01001025") + _s(est, "B01001044") + _s(est, "B01001045")
              + _s(est, "B01001046") + _s(est, "B01001047") + _s(est, "B01001048") + _s(est, "B01001049"))
    race_tot = _s(est, "B03002001") or pop
    pov_tot = _s(est, "B17001001")
    fb_tot = _s(est, "B05002001") or pop

    # Voting-age (18+) and citizen voting-age population from B05003 (real), else age fallback.
    vap = int(_s(est, "B05003008") + _s(est, "B05003019")) or int(age_tot - under18)
    cvap = int(_s(est, "B05003009") + _s(est, "B05003011")
               + _s(est, "B05003020") + _s(est, "B05003022")) or vap
    return {
        "population": int(pop),
        "median_income": _num(est.get("B19013001")),
        "poverty_rate": _ratio(_s(est, "B17001002"), pov_tot),
        "college_attainment_rate": _ratio(college, edu_tot),
        "renter_share": _ratio(_s(est, "B25003003"), ten_tot),
        "homeowner_share": _ratio(_s(est, "B25003002"), ten_tot),
        "median_home_value": _num(est.get("B25077001")),
        "median_rent": _num(est.get("B25064001")),
        "foreign_born_share": _ratio(_s(est, "B05002013"), fb_tot),
        "white_share": _ratio(_s(est, "B03002003"), race_tot),
        "black_share": _ratio(_s(est, "B03002004"), race_tot),
        "hispanic_share": _ratio(_s(est, "B03002012"), race_tot),
        "asian_share": _ratio(_s(est, "B03002006"), race_tot),
        "under_18_share": _ratio(under18, age_tot),
        "over_65_share": _ratio(over65, age_tot),
        # latents for the power/representation calc (not exported directly):
        "_vap": vap,
        "_cvap": cvap,
    }


# ---------------------------------------------------------------- mock fallback
def _rng(fips: str, seed: int) -> random.Random:
    return random.Random(seed ^ (int(fips) * 2_654_435_761 & 0xFFFFFFFF))


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def generate_mock_demographics(
    fips: str, seed: int = config.SampleConfig.seed, urban_hint: float | None = None
) -> dict:
    """Deterministic mock demographics — fallback only when the ACS fetch fails."""
    r = _rng(fips, seed)
    base = _clamp(r.betavariate(2, 3) + r.gauss(0, 0.08))
    urban = _clamp(0.58 * urban_hint + 0.42 * base) if urban_hint is not None else base
    edu = _clamp(0.12 + 0.45 * urban + r.gauss(0, 0.07))
    income_factor = _clamp(0.5 * edu + 0.4 * urban + r.gauss(0, 0.08))
    population = int(max(700, math.exp(8.2 + 6.0 * urban + r.gauss(0, 0.85))))
    median_income = round(32_000 + 78_000 * income_factor + r.gauss(0, 4_000))
    poverty_rate = round(_clamp(0.22 - 0.18 * income_factor + r.gauss(0, 0.03), 0.02, 0.45), 3)
    renter_share = round(_clamp(0.16 + 0.5 * urban + r.gauss(0, 0.06)), 3)
    median_home_value = round(95_000 + 820_000 * (0.6 * urban + 0.5 * income_factor) + r.gauss(0, 25_000))
    foreign_born_share = round(_clamp(0.01 + 0.22 * urban * r.random() + r.gauss(0, 0.02), 0, 0.45), 3)
    w = max(0.05, 0.75 - 0.35 * urban + r.gauss(0, 0.12))
    b = max(0.0, 0.12 * r.random() + 0.10 * (1 - urban) * r.random())
    h = max(0.0, foreign_born_share * 1.4 + 0.10 * r.random())
    a = max(0.0, 0.10 * urban * r.random())
    tot = w + b + h + a + max(0.0, 0.05 * r.random())
    white, black, hispanic, asian = (round(x / tot, 3) for x in (w, b, h, a))
    under_18 = round(_clamp(0.27 - 0.06 * urban + r.gauss(0, 0.03), 0.12, 0.34), 3)
    over_65 = round(_clamp(0.13 + 0.08 * (1 - urban) + r.gauss(0, 0.03), 0.07, 0.34), 3)
    return {
        "population": population, "median_income": median_income, "poverty_rate": poverty_rate,
        "college_attainment_rate": round(edu, 3), "renter_share": renter_share,
        "homeowner_share": round(1 - renter_share, 3), "median_home_value": int(median_home_value),
        "median_rent": int(median_home_value / 230 + 350), "foreign_born_share": foreign_born_share,
        "white_share": white, "black_share": black, "hispanic_share": hispanic, "asian_share": asian,
        "under_18_share": under_18, "over_65_share": over_65,
        "_vap": int(population * (1 - under_18)),
        "_cvap": int(population * (1 - under_18) * (1 - 0.5 * foreign_born_share)),
    }
