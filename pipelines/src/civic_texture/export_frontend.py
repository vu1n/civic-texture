"""Write the static assets the web app reads from apps/web/public/data/."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from . import config
from .schemas import (
    CAVEATS,
    METRICS,
    POLITICAL_SHIFT_LABELS,
    SCATTER_AXES,
    SCORE_WEIGHTS,
    THEMES,
)

_PRIVATE = ("_urban", "_income_factor")


def _write_json(path, obj, *, pretty: bool = False) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=2 if pretty else None,
                      separators=None if pretty else (",", ":"))
    path.write_text(text)
    return len(text.encode())


_MOCK_CAVEAT = "In this build, demographic, election, and representation metrics are mock/synthetic placeholders."


def _caveats(mock_flags: dict, any_mock: bool) -> list[str]:
    """Swap the data-provenance caveat to match whether demographics/elections are real."""
    out = [c for c in CAVEATS if c != _MOCK_CAVEAT]
    if any_mock:
        out.append(_MOCK_CAVEAT)
    else:
        out.append("Demographics are ACS 5-year estimates and elections are county presidential "
                   "returns (2008–2024); citizen voting-age population is approximated from "
                   "citizenship and age, so representation metrics are estimates.")
    return out


def _quantiles(sorted_vals: list[float], qs: list[float]) -> list[float]:
    out = []
    n = len(sorted_vals)
    if n == 0:
        return [0.0 for _ in qs]
    for q in qs:
        pos = q * (n - 1)
        lo = int(pos)
        frac = pos - lo
        hi = min(lo + 1, n - 1)
        out.append(round(sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac, 4))
    return out


def _metric_stats(records: list[dict]) -> dict:
    """Per-metric domain + quantile stops for legends/choropleth ramps."""
    stats: dict[str, dict] = {}
    qs = [0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0]
    for m in METRICS:
        key = m["key"]
        if m["kind"] == "categorical":
            cats = sorted({r.get(key) for r in records if r.get(key)},
                          key=lambda c: POLITICAL_SHIFT_LABELS.index(c)
                          if c in POLITICAL_SHIFT_LABELS else 99)
            stats[key] = {"kind": "categorical", "categories": cats}
            continue
        vals = sorted(float(r[key]) for r in records if r.get(key) is not None)
        if not vals:
            stats[key] = {"kind": m["kind"], "domain": [0, 1], "stops": [], "diverging": False}
            continue
        diverging = m["kind"] in ("margin",) or key == "mismatch_score"
        stats[key] = {
            "kind": m["kind"],
            "domain": [round(vals[0], 4), round(vals[-1], 4)],
            "stops": _quantiles(vals, qs),
            "diverging": diverging,
        }
    return stats


def export_all(*, counties_geojson, states_geojson, records, cards, source, counts,
               unmatched, mock_flags=None, model_info=None, pretty_meta=True):
    mock_flags = mock_flags or {"demographics": True, "elections": True, "power": True}
    any_mock = any(mock_flags.values())
    clean_records = [{k: v for k, v in r.items() if k not in _PRIVATE} for r in records]

    sizes = {}
    sizes["counties.geojson"] = _write_json(config.WEB_DATA / "counties.geojson", counties_geojson)
    sizes["states.geojson"] = _write_json(config.WEB_DATA / "states.geojson", states_geojson)
    sizes["county_metrics.json"] = _write_json(config.WEB_DATA / "county_metrics.json", clean_records)
    sizes["law_cards_sample.json"] = _write_json(config.WEB_DATA / "law_cards_sample.json", cards)

    metadata = {
        "name": "Civic Texture",
        "tagline": "See the hidden grain of local law, power, and representation.",
        "build_time": datetime.now(timezone.utc).isoformat(),
        "generated_with": source,
        "metrics_source": "sample" if source == "build_sample" else "full",
        "mock": mock_flags,
        "counts": {
            **counts,
            "counties_with_data": len(clean_records),
            "law_cards": len(cards),
            "unmatched_county_rows": unmatched,
        },
        "themes": [{"key": t["key"], "label": t["label"], "blurb": t["blurb"],
                    "terms": t["terms"]} for t in THEMES],
        "metrics": METRICS,
        "metric_stats": _metric_stats(clean_records),
        "scatter_axes": [{"key": k, "label": _axis_label(k)} for k in dict.fromkeys(SCATTER_AXES)],
        "score_weights": SCORE_WEIGHTS,
        "mismatch_model": model_info,
        "political_shift_labels": POLITICAL_SHIFT_LABELS,
        "caveats": _caveats(mock_flags, any_mock),
    }
    sizes["metadata.json"] = _write_json(config.WEB_DATA / "metadata.json", metadata, pretty=pretty_meta)

    # Mirror metrics + cards into data/processed for inspection.
    _write_json(config.PROCESSED / "county_metrics.json", clean_records, pretty=True)
    return sizes


_AXIS_LABELS = {m["key"]: m["label"] for m in METRICS}
_EXTRA_LABELS = {
    "renter_share": "Renter Share", "college_attainment_rate": "College Attainment",
    "median_home_value": "Median Home Value", "median_income": "Median Income",
    "poverty_rate": "Poverty Rate", "foreign_born_share": "Foreign-Born Share",
    "population": "Population", "law_count": "Law Count (sampled)",
    "dem_margin_change_2012_2024": "Dem Margin Change '12→'24",
}


def _axis_label(key: str) -> str:
    return _AXIS_LABELS.get(key) or _EXTRA_LABELS.get(key) or key
