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


def make_resolver(crosswalk: dict, by_state: dict):
    """Return resolve(state_abbr, county_slug) -> fips | None, with substring fallback."""
    cache: dict[tuple[str, str], str | None] = {}

    def resolve(state: str, county_slug: str | None) -> str | None:
        if not county_slug:
            return None
        st = state.lower()
        key = (st, county_slug)
        if key in cache:
            return cache[key]
        norm = normalize_county(county_slug)
        fips = crosswalk.get((st, norm))
        if fips is None:
            # Consolidated-government fallback: longest county name that is a substring.
            best, best_len = None, 0
            for cand_norm, cand_fips in by_state.get(st, []):
                if cand_norm and cand_norm in norm and len(cand_norm) > best_len:
                    best, best_len = cand_fips, len(cand_norm)
            fips = best
        cache[key] = fips
        return fips

    return resolve
