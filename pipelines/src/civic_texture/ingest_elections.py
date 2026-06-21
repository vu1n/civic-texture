"""County presidential election trends.

Primary: **real** county returns 2008–2024 from the tonmcg/US_County_Level_Election_Results_08-24
GitHub CSVs (keyless). Fallback: deterministic mock seeded from FIPS (only if the fetch fails).
CSVs are cached to data/raw/.
"""
from __future__ import annotations

import csv
import io
import random

import httpx

from . import config

YEARS = [2008, 2012, 2016, 2020, 2024]
_BASE = "https://raw.githubusercontent.com/tonmcg/US_County_Level_Election_Results_08-24/master"
# 2020/2024 single files share the (county_fips, votes_dem, votes_gop, total_votes) schema.
# The 2016 single file uses a different schema (combined_fips), so 2016 is taken from the
# combined 08-16 file instead — which carries dem_2008/2012/2016 reliably.
_SINGLE = {2020: f"{_BASE}/2020_US_County_Level_Presidential_Results.csv",
           2024: f"{_BASE}/2024_US_County_Level_Presidential_Results.csv"}
_COMBINED = f"{_BASE}/US_County_Level_Presidential_Results_08-16.csv"  # 2008, 2012, 2016


def _get(client: httpx.Client, url: str, cache_name: str) -> str:
    cache = config.RAW / cache_name
    if cache.exists() and cache.stat().st_size > 200:
        return cache.read_text()
    r = client.get(url, timeout=60, follow_redirects=True)
    r.raise_for_status()
    cache.write_text(r.text)
    return r.text


def _margin(dem: float, gop: float, total: float) -> float | None:
    return round((dem - gop) / total * 100, 1) if total else None


def fetch_elections() -> dict[str, dict]:
    """Return {county_fips: {dem_margin_<year>..., total_votes_2024}}."""
    out: dict[str, dict] = {}
    with httpx.Client(timeout=60) as client:
        # Individual years (clean schema).
        for year, url in _SINGLE.items():
            text = _get(client, url, f"elections_{year}.csv")
            for row in csv.DictReader(io.StringIO(text)):
                fips = str(row.get("county_fips", "")).strip().zfill(5)
                if not fips.isdigit():
                    continue
                dem, gop, tot = (float(row["votes_dem"]), float(row["votes_gop"]), float(row["total_votes"]))
                rec = out.setdefault(fips, {})
                rec[f"dem_margin_{year}"] = _margin(dem, gop, tot)
                if year == 2024:
                    rec["total_votes_2024"] = int(tot)
                    rec["third_party_share_2024"] = round((tot - dem - gop) / tot, 4) if tot else None
        # Combined file supplies 2008/2012/2016 (2016 single file has an incompatible schema).
        text = _get(client, _COMBINED, "elections_08_16.csv")
        for row in csv.DictReader(io.StringIO(text)):
            fips = str(row.get("fips_code", "")).strip().zfill(5)
            if not fips.isdigit():
                continue
            rec = out.setdefault(fips, {})
            for year in (2008, 2012, 2016):
                try:
                    dem, gop, tot = (float(row[f"dem_{year}"]), float(row[f"gop_{year}"]), float(row[f"total_{year}"]))
                except (KeyError, ValueError):
                    continue
                rec[f"dem_margin_{year}"] = _margin(dem, gop, tot)
    print(f"      elections: {len(out)} counties, years {YEARS}")
    return out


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


def real_elections(fips: str, data: dict | None) -> dict | None:
    """Build the elections record from real returns. None if 2024 margin is missing."""
    rec = (data or {}).get(fips)
    if not rec or rec.get("dem_margin_2024") is None:
        return None
    margins = {f"dem_margin_{y}": rec.get(f"dem_margin_{y}") for y in YEARS}
    m24 = margins["dem_margin_2024"]
    m12 = margins.get("dem_margin_2012")
    m16 = margins.get("dem_margin_2016")
    m08 = margins.get("dem_margin_2008")
    change_12_24 = round(m24 - m12, 1) if m12 is not None else 0.0
    change_16_24 = round(m24 - m16, 1) if m16 is not None else 0.0
    first = m08 if m08 is not None else (m12 if m12 is not None else m24)
    slope = round((m24 - first) / (YEARS[-1] - YEARS[0]) * 4, 2)
    return {
        **margins,
        "dem_margin_change_2012_2024": change_12_24,
        "dem_margin_change_2016_2024": change_16_24,
        "dem_margin_slope_2008_2024": slope,
        "political_shift_label": shift_label(m24, change_12_24),
    }


def generate_mock_elections(fips: str, demo: dict, seed: int = config.SampleConfig.seed) -> dict:
    """Deterministic mock — fallback only when the real fetch fails."""
    r = random.Random((seed + 7) ^ (int(fips) * 40_503 & 0xFFFFFFFF))
    urban = demo.get("_urban", 0.4)
    edu = demo.get("college_attainment_rate", 0.25)
    renter = demo.get("renter_share", 0.35)
    base = (-30 + 70 * (0.45 * urban + 0.35 * edu + 0.20 * renter)) + r.gauss(0, 8)
    drift = (urban - 0.45) * 2.2 + r.gauss(0, 1.2)
    margins: dict[str, float] = {}
    for i, yr in enumerate(YEARS):
        val = max(-95, min(95, base + (i - 2) * drift + r.gauss(0, 2.5)))
        margins[f"dem_margin_{yr}"] = round(val, 1)
    m24 = margins["dem_margin_2024"]
    change_12_24 = round(m24 - margins["dem_margin_2012"], 1)
    return {
        **margins,
        "dem_margin_change_2012_2024": change_12_24,
        "dem_margin_change_2016_2024": round(m24 - margins["dem_margin_2016"], 1),
        "dem_margin_slope_2008_2024": round((m24 - margins["dem_margin_2008"]) / 16 * 4, 2),
        "political_shift_label": shift_label(m24, change_12_24),
    }
