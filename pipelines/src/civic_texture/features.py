"""Engineered exogenous features for the mismatch model.

Geometry-derived (density, latitude, region), political texture (volatility, third-party,
lean-vs-state), policy regime (alcohol control, cannabis), and a few ratios. All non-law, so
they're safe predictors of law texture. Mutates the per-county records in place.
"""
from __future__ import annotations

import math
import statistics
from collections import defaultdict

# Census region / division by USPS abbrev (uppercase, matching record["state"]).
_REGION = {
    "Northeast": ["CT", "ME", "MA", "NH", "RI", "VT", "NJ", "NY", "PA"],
    "Midwest": ["IL", "IN", "MI", "OH", "WI", "IA", "KS", "MN", "MO", "NE", "ND", "SD"],
    "South": ["DE", "FL", "GA", "MD", "NC", "SC", "VA", "DC", "WV", "AL", "KY", "MS", "TN",
              "AR", "LA", "OK", "TX"],
    "West": ["AZ", "CO", "ID", "MT", "NV", "NM", "UT", "WY", "AK", "CA", "HI", "OR", "WA"],
}
STATE_REGION = {s: r for r, ss in _REGION.items() for s in ss}

# Alcohol-beverage "control" states (state monopoly on some sales) — exogenous policy regime.
CONTROL_STATES = {"AL", "ID", "IA", "ME", "MI", "MS", "MT", "NH", "NC", "OH", "OR", "PA",
                  "UT", "VA", "VT", "WV", "WY"}
# States with legal recreational cannabis as of 2024 (state-level policy regime).
CANNABIS_REC = {"AK", "AZ", "CA", "CO", "CT", "DE", "IL", "ME", "MD", "MA", "MI", "MN", "MO",
                "MT", "NV", "NJ", "NM", "NY", "OH", "OR", "RI", "VT", "VA", "WA", "DC"}

_R_MILES = 3958.7613


def _ring_area_sqmi(ring: list[list[float]]) -> float:
    """Spherical polygon area of a lon/lat ring, in square miles (unsigned)."""
    if len(ring) < 4:
        return 0.0
    total = 0.0
    for i in range(len(ring) - 1):
        lon1, lat1 = math.radians(ring[i][0]), math.radians(ring[i][1])
        lon2, lat2 = math.radians(ring[i + 1][0]), math.radians(ring[i + 1][1])
        total += (lon2 - lon1) * (2 + math.sin(lat1) + math.sin(lat2))
    return abs(total) * _R_MILES * _R_MILES / 2.0


def _geom_area_centroid(geom: dict) -> tuple[float, float, float]:
    """Return (area_sqmi, centroid_lon, centroid_lat) for a Polygon/MultiPolygon."""
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    area = 0.0
    sx = sy = sn = 0.0
    for poly in polys:
        ext = _ring_area_sqmi(poly[0])
        holes = sum(_ring_area_sqmi(r) for r in poly[1:])
        area += max(0.0, ext - holes)
        for x, y in poly[0]:
            sx += x
            sy += y
            sn += 1
    return area, (sx / sn if sn else 0.0), (sy / sn if sn else 0.0)


def _adjacency(counties_geojson: dict) -> dict[str, set[str]]:
    """County adjacency from shared boundary vertices (us-atlas topology → identical coords)."""
    pt2c: dict[tuple, set] = defaultdict(set)
    for f in counties_geojson["features"]:
        fips = str(f["properties"]["county_fips"])
        g = f.get("geometry")
        if not g:
            continue
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        pts = {(round(x, 3), round(y, 3)) for poly in polys for ring in poly for x, y in ring}
        for p in pts:
            pt2c[p].add(fips)
    adj: dict[str, set[str]] = defaultdict(set)
    for cs in pt2c.values():
        if len(cs) < 2:
            continue
        cs = list(cs)
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                adj[cs[i]].add(cs[j])
                adj[cs[j]].add(cs[i])
    return adj


def add_border_decomposition(records: list[dict]) -> None:
    """Split each border county's law-texture gap into demographic-predicted vs state-line effect.

    Runs AFTER the model (needs expected/mismatch). border_texture_gap = demo_predicted + state_effect.
    state_effect = avg(self.mismatch − neighbor.mismatch) over cross-state neighbors.
    """
    by = {r["county_fips"]: r for r in records}
    for rec in records:
        neigh = [by[n["county_fips"]] for n in rec.get("cross_state_neighbors", [])
                 if n["county_fips"] in by and isinstance(by[n["county_fips"]].get("expected_law_texture_score"), (int, float))]
        if neigh and isinstance(rec.get("expected_law_texture_score"), (int, float)):
            rec["border_demo_predicted"] = round(
                statistics.fmean(rec["expected_law_texture_score"] - n["expected_law_texture_score"] for n in neigh), 1)
            rec["border_state_effect"] = round(
                statistics.fmean(rec["mismatch_score"] - n["mismatch_score"] for n in neigh), 1)
        else:
            rec["border_demo_predicted"] = None
            rec["border_state_effect"] = None


def add_features(records: list[dict], counties_geojson: dict, elections: dict | None) -> None:
    by_fips = {r["county_fips"]: r for r in records}

    # --- geometry: land area, density, latitude, region dummies ---
    for f in counties_geojson["features"]:
        rec = by_fips.get(str(f["properties"]["county_fips"]))
        if not rec or not f.get("geometry"):
            continue
        area, _lon, lat = _geom_area_centroid(f["geometry"])
        pop = rec.get("population") or 0
        rec["land_area_sqmi"] = round(area, 1)
        rec["latitude"] = round(lat, 3)
        rec["population_density"] = round(pop / area, 2) if area else None
        rec["log_density"] = round(math.log10(max(0.1, pop / area)), 3) if area else None
        rec["log_population"] = round(math.log10(max(1, pop)), 3) if pop else None

    # --- region dummies + policy regime ---
    for rec in records:
        st = rec["state"]
        region = STATE_REGION.get(st, "")
        rec["region_south"] = 1 if region == "South" else 0
        rec["region_west"] = 1 if region == "West" else 0
        rec["region_midwest"] = 1 if region == "Midwest" else 0  # Northeast = baseline
        rec["control_state"] = 1 if st in CONTROL_STATES else 0
        rec["cannabis_rec"] = 1 if st in CANNABIS_REC else 0

    # --- derived ratios ---
    for rec in records:
        shares = [rec.get(k) for k in ("white_share", "black_share", "hispanic_share", "asian_share")]
        shares = [s for s in shares if s is not None]
        other = max(0.0, 1 - sum(shares))
        rec["diversity_index"] = round(1 - sum(s * s for s in shares) - other * other, 4) if shares else None
        rent, inc = rec.get("median_rent"), rec.get("median_income")
        rec["rent_burden"] = round(rent * 12 / inc, 4) if (rent and inc) else None
        u18, o65 = rec.get("under_18_share"), rec.get("over_65_share")
        work = (1 - (u18 or 0) - (o65 or 0))
        rec["dependency_ratio"] = round(((u18 or 0) + (o65 or 0)) / work, 4) if work > 0 else None

    # --- political texture (5 cycles + third-party + lean vs state) ---
    state_margins: dict[str, list[float]] = {}
    for rec in records:
        m24 = rec.get("dem_margin_2024")
        if m24 is not None:
            state_margins.setdefault(rec["state"], []).append(m24)
    state_mean = {s: statistics.fmean(v) for s, v in state_margins.items()}
    for rec in records:
        series = [rec.get(f"dem_margin_{y}") for y in (2008, 2012, 2016, 2020, 2024)]
        series = [v for v in series if v is not None]
        rec["vote_volatility"] = round(statistics.pstdev(series), 2) if len(series) >= 2 else None
        m24 = rec.get("dem_margin_2024")
        rec["lean_vs_state"] = round(m24 - state_mean.get(rec["state"], m24), 2) if m24 is not None else None
        erec = (elections or {}).get(rec["county_fips"], {})
        rec["third_party_share_2024"] = erec.get("third_party_share_2024")

    # --- cross-state border discontinuity (adjacency from polygons), per dimension ---
    DIMS = [
        ("law_texture_score", "border_texture_gap"),
        ("housing_texture_score", "housing_border_gap"),
        ("enforcement_texture_score", "enforcement_border_gap"),
        ("morality_texture_score", "morality_border_gap"),
    ]
    adj = _adjacency(counties_geojson)
    for rec in records:
        fips = rec["county_fips"]
        neighbors = adj.get(fips, set())
        cross = [by_fips[n] for n in neighbors if n[:2] != fips[:2] and n in by_fips
                 and isinstance(by_fips[n].get("law_texture_score"), (int, float))]
        rec["is_border_county"] = any(n[:2] != fips[:2] for n in neighbors)
        # Select the stored top-6 first, then compute gaps over THAT subset so the gap and the
        # demographics/state-effect decomposition (also over cross_state_neighbors) stay consistent.
        top = sorted(cross, key=lambda c: -abs((rec.get("law_texture_score") or 0) - (c["law_texture_score"] or 0)))[:6]
        for score_key, gap_key in DIMS:
            vals = [c[score_key] for c in top if isinstance(c.get(score_key), (int, float))]
            rec[gap_key] = (round(rec[score_key] - statistics.fmean(vals), 1)
                            if vals and isinstance(rec.get(score_key), (int, float)) else None)
        rec["cross_state_neighbors"] = [
            {"county_fips": c["county_fips"], "county_name": c["county_name"], "state": c["state"],
             "law_texture_score": c["law_texture_score"],
             "housing_texture_score": c.get("housing_texture_score"),
             "enforcement_texture_score": c.get("enforcement_texture_score"),
             "morality_texture_score": c.get("morality_texture_score")} for c in top]
