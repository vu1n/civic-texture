"""Aggregate classified law chunks to counties and compute all derived metrics.

Pure-Python (no numpy). All composite scores are percentile-based across the counties in the
build, so they are relative to this build's universe.
"""
from __future__ import annotations

from collections import defaultdict

from .classify_laws import classify_to_dict
from .features import add_border_decomposition, add_features
from .ingest_acs import fetch_acs, generate_mock_demographics, real_demographics
from .ingest_elections import fetch_elections, generate_mock_elections, real_elections
from .model import compute_mismatch
from .schemas import (
    LOCUS_SCORES,
    RULE_WITHOUT_VOICE_WEIGHTS,
    SCORE_WEIGHTS,
    THEME_KEYS,
)


def pct_rank(values: dict[str, float | None]) -> dict[str, float | None]:
    """Fractional percentile rank in [0,1] (mid-rank for ties); None passes through."""
    present = sorted(v for v in values.values() if v is not None)
    n = len(present)
    if n == 0:
        return {k: None for k in values}
    # Precompute counts via bisect for speed.
    import bisect
    out: dict[str, float | None] = {}
    for k, v in values.items():
        if v is None:
            out[k] = None
            continue
        lo = bisect.bisect_left(present, v)
        hi = bisect.bisect_right(present, v)
        out[k] = round((lo + (hi - lo) / 2) / n, 4)
    return out


def _mean(total: float, count: int) -> float | None:
    return round(total / count, 4) if count else None


def aggregate(rows, resolve_fips, fips_meta: dict, cards_per_county: int):
    """Classify rows, attach FIPS, accumulate per-county aggregates and candidate law cards.

    `rows` may be a list or a generator (build_all streams). Card candidates are bounded per
    county so streaming the full dataset stays memory-safe.
    """
    agg: dict[str, dict] = {}
    cards_by_fips: dict[str, list[dict]] = defaultdict(list)
    cand_cap = max(64, cards_per_county * 4)
    unmatched = 0

    def blank() -> dict:
        return {
            "law_count": 0, "substantive_law_count": 0,
            "score_sums": {s: 0.0 for s in LOCUS_SCORES},
            "score_counts": {s: 0 for s in LOCUS_SCORES},
            "theme_flagged": {t: 0 for t in THEME_KEYS},
        }

    for i, row in enumerate(rows):
        fips = resolve_fips(row.get("state", ""), row.get("county"), row.get("city"))
        if not fips or fips not in fips_meta:
            unmatched += 1
            continue
        a = agg.setdefault(fips, blank())
        a["law_count"] += 1
        substantive = bool(row.get("is_substantive"))
        if substantive:
            a["substantive_law_count"] += 1
        for s in LOCUS_SCORES:
            v = row.get(s)
            if v is not None:
                a["score_sums"][s] += float(v)
                a["score_counts"][s] += 1

        cls = classify_to_dict(row.get("header"), row.get("content"))
        if substantive:
            for theme in cls["themes"]:
                a["theme_flagged"][theme] += 1
        if cls["themes"]:
            cards_by_fips[fips].append({
                "law_id": f"{fips}-{i}",
                "county_fips": fips,
                "state": fips_meta[fips]["state"],
                "county": fips_meta[fips]["county_name"],
                "city": row.get("city"),
                "header": (row.get("header") or "").lstrip("# ").strip(),
                "excerpt": cls["excerpt"],
                "themes": cls["themes"],
                "confidence": cls["confidence"],
                "matched_terms": cls["matched_terms"],
                "opacity": row.get("opacity"),
                "paternalism": row.get("paternalism"),
                "enforcement_discretion": row.get("enforcement_discretion"),
                "problem_salience": row.get("problem_salience"),
            })
            if len(cards_by_fips[fips]) > cand_cap:
                cards_by_fips[fips].sort(key=lambda c: (c["confidence"], len(c["themes"])), reverse=True)
                del cards_by_fips[fips][cards_per_county * 2:]

    # Keep the highest-confidence, theme-diverse cards per county.
    cards: list[dict] = []
    for fips, lst in cards_by_fips.items():
        lst.sort(key=lambda c: (c["confidence"], len(c["themes"])), reverse=True)
        cards.extend(lst[:cards_per_county])

    return agg, cards, unmatched


def build_county_metrics(agg: dict, fips_meta: dict, seed: int, counties_geojson: dict | None = None):
    """Turn aggregates into the flat county records the frontend consumes."""
    fipses = list(agg.keys())

    # --- base aggregates ---
    base: dict[str, dict] = {}
    for fips in fipses:
        a = agg[fips]
        rec = {
            **fips_meta[fips],
            "law_count": a["law_count"],
            "substantive_law_count": a["substantive_law_count"],
        }
        sub = a["substantive_law_count"] or a["law_count"] or 1
        for s in LOCUS_SCORES:
            rec[f"mean_{s}"] = _mean(a["score_sums"][s], a["score_counts"][s])
        for t in THEME_KEYS:
            rec[f"{t}_share"] = round(a["theme_flagged"][t] / sub, 4)
        base[fips] = rec

    # --- percentiles of components ---
    pcts: dict[str, dict] = {}
    for s in LOCUS_SCORES:
        pcts[f"{s}_pct"] = pct_rank({f: base[f][f"mean_{s}"] for f in fipses})
    for t in THEME_KEYS:
        pcts[f"{t}_share_pct"] = pct_rank({f: base[f][f"{t}_share"] for f in fipses})

    def composite(fips: str, weights: dict[str, float]) -> float:
        total = 0.0
        for comp, w in weights.items():
            p = pcts[comp][fips]
            total += w * (p if p is not None else 0.5)
        return round(total * 100, 1)

    for fips in fipses:
        for score_key, weights in SCORE_WEIGHTS.items():
            base[fips][score_key] = composite(fips, weights)

    # --- demographics + elections: real (ACS/CensusReporter + tonmcg), mock fallback ---
    states = sorted({f[:2] for f in fipses})
    try:
        acs = fetch_acs(states)
    except Exception as e:  # noqa: BLE001 - any failure falls back to mock, loudly
        print(f"      ! ACS fetch failed ({e}); falling back to mock demographics")
        acs = None
    try:
        elections = fetch_elections()
    except Exception as e:  # noqa: BLE001
        print(f"      ! elections fetch failed ({e}); falling back to mock elections")
        elections = None

    # Per-county provenance: if the GLOBAL fetch worked, a county whose FIPS is simply absent
    # upstream (e.g. deprecated CT counties, AK boroughs not keyed by FIPS) gets NULL fields — we
    # never fabricate-and-mislabel. Mock is used only as a whole-build fallback when the fetch failed.
    acs_ok, elect_ok = bool(acs), bool(elections)
    law_pct = pct_rank({f: base[f]["law_count"] for f in fipses})
    real_demo_n = real_elect_n = 0
    for fips in fipses:
        real_demo = real_demographics(fips, acs.get(fips)) if acs_ok else None
        demo = real_demo if real_demo is not None else (
            generate_mock_demographics(fips, seed, urban_hint=law_pct[fips]) if not acs_ok else None)
        real_elect = real_elections(fips, elections) if elect_ok else None
        elect = real_elect if real_elect is not None else (
            generate_mock_elections(fips, demo or {}, seed) if not elect_ok else None)

        rec = base[fips]
        rec["demographics_real"] = real_demo is not None or not acs_ok
        rec["elections_real"] = real_elect is not None or not elect_ok
        real_demo_n += 1 if real_demo is not None else 0
        real_elect_n += 1 if real_elect is not None else 0

        if elect:
            rec.update(elect)
        if demo:
            # Power / representation: real VAP + CVAP (ACS B05003); turnout = real 2024 votes / VAP.
            pop = demo["population"]
            vap = int(demo.get("_vap") or pop * (1 - (demo.get("under_18_share") or 0.23)))
            cvap = int(demo.get("_cvap") or vap)
            noncit_vap = 1 - (cvap / vap) if vap else 0.0
            votes24 = (elections or {}).get(fips, {}).get("total_votes_2024") if elect_ok else None
            turnout = round(min(0.98, votes24 / vap), 3) if (votes24 and vap) else None
            renter = demo.get("renter_share") or 0.0
            rec.update({
                "total_population": pop,
                "voting_age_population": vap,
                "citizen_voting_age_population": cvap,
                "cvap_share": round(cvap / pop, 4) if pop else None,
                "turnout_rate": turnout,
                "governed_vs_voting_gap": round(1 - cvap / pop, 4) if pop else None,
                "renter_representation_gap": round(renter * (1 - (turnout if turnout is not None else 0.5)), 4),
                "minority_cvap_gap": round((1 - (demo.get("white_share") or 0.0)) * noncit_vap, 4),
            })
            for k, v in demo.items():
                if not k.startswith("_"):
                    rec[k] = v
        # else: demographic / power fields are left absent (null) — not fabricated.

    n = len(fipses) or 1
    mock_flags = {"demographics": not acs_ok, "elections": not elect_ok}  # whole-build fallback only
    mock_flags["power"] = mock_flags["demographics"]
    print(f"      real demographics {real_demo_n}/{n}, real elections {real_elect_n}/{n} "
          f"({n - real_demo_n} counties null-not-fabricated; mock flags {mock_flags})")

    # --- Rule Without Voice (needs texture + demographic percentiles) ---
    rwv_pcts = {
        "governed_vs_voting_gap_pct": pct_rank({f: base[f].get("governed_vs_voting_gap") for f in fipses}),
        "renter_share_pct": pct_rank({f: base[f].get("renter_share") for f in fipses}),
        "minority_cvap_gap_pct": pct_rank({f: base[f].get("minority_cvap_gap") for f in fipses}),
        "enforcement_texture_pct": pct_rank({f: base[f]["enforcement_texture_score"] for f in fipses}),
        "housing_texture_pct": pct_rank({f: base[f]["housing_texture_score"] for f in fipses}),
    }
    for fips in fipses:
        if not base[fips].get("demographics_real"):
            base[fips]["rule_without_voice_score"] = None  # representation needs real ACS
            continue
        total = sum(w * (rwv_pcts[c][fips] if rwv_pcts[c][fips] is not None else 0.5)
                    for c, w in RULE_WITHOUT_VOICE_WEIGHTS.items())
        base[fips]["rule_without_voice_score"] = round(total * 100, 1)

    records = list(base.values())
    records.sort(key=lambda r: r["county_fips"])

    # --- engineered exogenous features (geometry, political texture, policy, migration) ---
    if counties_geojson:
        add_features(records, counties_geojson, elections)

    # --- Mismatch: per-dimension fitted-model residuals (actual − predicted texture) ---
    model_info = compute_mismatch(records)
    add_border_decomposition(records)  # needs the model's expected/mismatch
    law = model_info.get("targets", {}).get("law_texture_score", {})
    print(f"      mismatch model ({model_info.get('n_features')} feats): law R² "
          f"insample={law.get('r2_insample')} cv5={law.get('r2_cv5')} loso={law.get('r2_loso')}")

    return records, mock_flags, model_info
