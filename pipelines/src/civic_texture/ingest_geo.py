"""County/state geometry + the (state, county_name) -> FIPS crosswalk.

Decodes us-atlas TopoJSON to GeoJSON in pure Python (no GeoPandas/GDAL needed) and builds
the crosswalk used to attach LOCUS county slugs to 5-digit FIPS codes.
"""
from __future__ import annotations

import json
import re

import httpx

from . import config
from .schemas import STATE_FIPS_TO_ABBR


CITY_CROSSWALK_URL = "https://raw.githubusercontent.com/kelvins/US-Cities-Database/main/csv/us_cities.csv"


def _norm_city(name: str) -> str:
    """Normalize a city name/slug for matching (LOCUS slugs ↔ crosswalk names)."""
    s = name.lower().replace("saint", "st")
    s = re.sub(r"[^a-z0-9]", "", s)
    s = re.sub(r"(city|town|village)$", "", s) if len(s) > 6 else s  # strip trailing type
    return s


def load_city_crosswalk() -> dict[tuple[str, str], str]:
    """Return {(state_abbr, norm_city): county_name} from the kelvins US cities CSV (cached)."""
    import csv

    dest = config.RAW / "us_cities.csv"
    if not (dest.exists() and dest.stat().st_size > 100_000):
        print(f"  downloading {CITY_CROSSWALK_URL}")
        with httpx.Client(follow_redirects=True, timeout=60) as c:
            r = c.get(CITY_CROSSWALK_URL)
            r.raise_for_status()
            dest.write_bytes(r.content)
    xw: dict[tuple[str, str], str] = {}
    with open(dest, newline="") as f:
        for row in csv.DictReader(f):
            key = (row["STATE_CODE"].lower(), _norm_city(row["CITY"]))
            xw.setdefault(key, row["COUNTY"])
    return xw


def _download(url: str, dest_name: str) -> dict:
    dest = config.RAW / dest_name
    if dest.exists() and dest.stat().st_size > 1000:
        return json.loads(dest.read_text())
    print(f"  downloading {url}")
    with httpx.Client(follow_redirects=True, timeout=60) as c:
        r = c.get(url)
        r.raise_for_status()
        dest.write_bytes(r.content)
    return json.loads(dest.read_text())


def _decode_arcs(topo: dict) -> list[list[list[float]]]:
    """Delta-decode + de-quantize every arc to absolute [lon, lat] points."""
    tr = topo.get("transform")
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            if tr:
                sx, sy = tr["scale"]
                tx, ty = tr["translate"]
                pts.append([x * sx + tx, y * sy + ty])
            else:
                pts.append([x, y])
        arcs.append(pts)
    return arcs


def _stitch(ring_idx: list[int], decoded: list, decimals: int) -> list[list[float]]:
    coords: list[list[float]] = []
    for idx in ring_idx:
        arc = decoded[idx] if idx >= 0 else decoded[~idx][::-1]
        coords.extend(arc[1:] if coords else arc)
    return [[round(x, decimals), round(y, decimals)] for x, y in coords]


def _geometry(geom: dict, decoded: list, decimals: int) -> dict | None:
    t = geom.get("type")
    if t == "Polygon":
        return {"type": "Polygon",
                "coordinates": [_stitch(r, decoded, decimals) for r in geom["arcs"]]}
    if t == "MultiPolygon":
        return {"type": "MultiPolygon",
                "coordinates": [[_stitch(r, decoded, decimals) for r in poly] for poly in geom["arcs"]]}
    return None


def normalize_county(slug: str) -> str:
    """LOCUS county slug -> bare letters, suffixes removed."""
    s = slug.lower()
    for suf in ("_city_and_borough", "_census_area", "_municipality", "_county", "_parish",
                "_borough", "_city"):
        s = re.sub(suf + r"$", "", s)
    return re.sub(r"[^a-z]", "", s)


def build_geo(decimals: int = 4) -> dict:
    """Return counties/states GeoJSON, the crosswalk, and FIPS metadata."""
    counties_topo = _download(config.US_ATLAS_COUNTIES, "counties-10m.json")
    states_topo = _download(config.US_ATLAS_STATES, "states-10m.json")

    c_dec = _decode_arcs(counties_topo)
    s_dec = _decode_arcs(states_topo)

    county_features: list[dict] = []
    crosswalk: dict[tuple[str, str], str] = {}
    by_state: dict[str, list[tuple[str, str]]] = {}  # abbr -> [(normname, fips)]
    fips_meta: dict[str, dict] = {}

    for g in counties_topo["objects"]["counties"]["geometries"]:
        fips = g["id"]
        abbr = STATE_FIPS_TO_ABBR.get(fips[:2])
        if not abbr:  # territories — skip in MVP
            continue
        name = g["properties"]["name"]
        geom = _geometry(g, c_dec, decimals)
        if geom is None:
            continue
        norm = re.sub(r"[^a-z]", "", name.lower())
        crosswalk[(abbr, norm)] = fips
        by_state.setdefault(abbr, []).append((norm, fips))
        fips_meta[fips] = {"county_fips": fips, "state": abbr.upper(), "county_name": name}
        county_features.append({
            "type": "Feature",
            "id": fips,
            "properties": {"county_fips": fips, "state": abbr.upper(), "county_name": name},
            "geometry": geom,
        })

    state_features: list[dict] = []
    for g in states_topo["objects"]["states"]["geometries"]:
        sf = g["id"]
        abbr = STATE_FIPS_TO_ABBR.get(sf)
        if not abbr:
            continue
        geom = _geometry(g, s_dec, decimals)
        if geom:
            state_features.append({
                "type": "Feature", "id": sf,
                "properties": {"state_fips": sf, "state": abbr.upper()}, "geometry": geom,
            })

    return {
        "counties_geojson": {"type": "FeatureCollection", "features": county_features},
        "states_geojson": {"type": "FeatureCollection", "features": state_features},
        "crosswalk": crosswalk,
        "by_state": by_state,
        "fips_meta": fips_meta,
    }


def make_resolver(crosswalk: dict, by_state: dict, city_xwalk: dict | None = None):
    """Return resolve(state, county_slug, city_slug) -> fips | None.

    County rows resolve by county name (with a consolidated-government substring fallback). City
    rows (county_slug missing) resolve via the city→county crosswalk → county name → FIPS.
    """
    cache: dict[tuple[str, str, str], str | None] = {}

    def _county_to_fips(st: str, county_slug: str) -> str | None:
        norm = normalize_county(county_slug)
        fips = crosswalk.get((st, norm))
        if fips is None:  # consolidated-government fallback: longest county name that is a substring
            best, best_len = None, 0
            for cand_norm, cand_fips in by_state.get(st, []):
                if cand_norm and cand_norm in norm and len(cand_norm) > best_len:
                    best, best_len = cand_fips, len(cand_norm)
            fips = best
        return fips

    def resolve(state: str, county_slug: str | None, city_slug: str | None = None) -> str | None:
        st = state.lower()
        key = (st, county_slug or "", city_slug or "")
        if key in cache:
            return cache[key]
        fips = None
        if county_slug:
            fips = _county_to_fips(st, county_slug)
        elif city_slug and city_xwalk is not None:
            county_name = city_xwalk.get((st, _norm_city(city_slug)))
            if county_name:
                fips = _county_to_fips(st, county_name)
        cache[key] = fips
        return fips

    return resolve
