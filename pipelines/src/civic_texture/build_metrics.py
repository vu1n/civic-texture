"""Aggregate classified law chunks to counties and compute all derived metrics.

Pure-Python (no numpy). All composite scores are percentile-based across the counties in the
build, so they are relative to this build's universe.
"""
from __future__ import annotations

from collections import defaultdict

from .classify_laws import classify_to_dict
from .ingest_acs import fetch_acs, generate_mock_demographics, real_demographics
from .ingest_elections import fetch_elections, generate_mock_elections, real_elections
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
        fips = resolve_fips(row.get("state", ""), row.get("county"))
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


def build_county_metrics(agg: dict, fips_meta: dict, seed: int) -> list[dict]:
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
    try:
        acs = fetch_acs()
    except Exception as e:  # noqa: BLE001 - any failure falls back to mock, loudly
        print(f"      ! ACS fetch failed ({e}); falling back to mock demographics")
        acs = None
    try:
        elections = fetch_elections()
    except Exception as e:  # noqa: BLE001
        print(f"      ! elections fetch failed ({e}); falling back to mock elections")
        elections = None

    law_pct = pct_rank({f: base[f]["law_count"] for f in fipses})
    real_demo_n = real_elect_n = 0
    for fips in fipses:
        demo = real_demographics(fips, acs.get(fips)) if acs else None
        if demo is None:
            demo = generate_mock_demographics(fips, seed, urban_hint=law_pct[fips])
        else:
            real_demo_n += 1
        elect = real_elections(fips, elections) if elections else None
        if elect is None:
            elect = generate_mock_elections(fips, demo, seed)
        else:
            real_elect_n += 1

        rec = base[fips]
        rec.update(elect)

        # Power / representation: real VAP + CVAP (ACS B05003); turnout = real 2024 votes / VAP.
        pop = demo["population"]
        under18 = demo.get("under_18_share") or 0.23
        vap = int(demo.get("_vap") or pop * (1 - under18))
        cvap = int(demo.get("_cvap") or vap)
        noncit_vap = 1 - (cvap / vap) if vap else 0.0
        votes24 = (elections or {}).get(fips, {}).get("total_votes_2024") if elections else None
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

    # mock flag is True only when we fell back to synthetic data (real used < half the counties).
    n = len(fipses) or 1
    mock_flags = {
        "demographics": not (bool(acs) and real_demo_n > 0.5 * n),
        "elections": not (bool(elections) and real_elect_n > 0.5 * n),
    }
    mock_flags["power"] = mock_flags["demographics"]  # representation derives from ACS
    print(f"      demographics real for {real_demo_n}/{n}, elections real for {real_elect_n}/{n} "
          f"(mock flags: {mock_flags})")

    # --- Rule Without Voice (needs texture + demographic percentiles) ---
    rwv_pcts = {
        "governed_vs_voting_gap_pct": pct_rank({f: base[f]["governed_vs_voting_gap"] for f in fipses}),
        "renter_share_pct": pct_rank({f: base[f]["renter_share"] for f in fipses}),
        "minority_cvap_gap_pct": pct_rank({f: base[f]["minority_cvap_gap"] for f in fipses}),
        "enforcement_texture_pct": pct_rank({f: base[f]["enforcement_texture_score"] for f in fipses}),
        "housing_texture_pct": pct_rank({f: base[f]["housing_texture_score"] for f in fipses}),
    }
    for fips in fipses:
        total = sum(w * (rwv_pcts[c][fips] if rwv_pcts[c][fips] is not None else 0.5)
                    for c, w in RULE_WITHOUT_VOICE_WEIGHTS.items())
        base[fips]["rule_without_voice_score"] = round(total * 100, 1)

    # --- Mismatch: percentile(actual law texture) - percentile(demographic/political proxy) ---
    proxy_raw: dict[str, float] = {}
    home_pct = pct_rank({f: base[f]["median_home_value"] for f in fipses})
    edu_pct = pct_rank({f: base[f]["college_attainment_rate"] for f in fipses})
    renter_pct = pct_rank({f: base[f]["renter_share"] for f in fipses})
    pop_pct = pct_rank({f: base[f]["population"] for f in fipses})
    pov_pct = pct_rank({f: base[f]["poverty_rate"] for f in fipses})
    def _p(d: dict, f: str) -> float:  # percentile with neutral fallback for missing data
        v = d[f]
        return v if v is not None else 0.5

    for fips in fipses:
        proxy_raw[fips] = (0.30 * _p(home_pct, fips) + 0.25 * _p(edu_pct, fips)
                           + 0.20 * _p(renter_pct, fips) + 0.15 * _p(pop_pct, fips)
                           + 0.10 * (1 - _p(pov_pct, fips)))
    proxy_pct = pct_rank(proxy_raw)
    texture_pct = pct_rank({f: base[f]["law_texture_score"] for f in fipses})
    for fips in fipses:
        mm = round((_p(texture_pct, fips) - _p(proxy_pct, fips)) * 100, 1)
        base[fips]["mismatch_score"] = mm
        base[fips]["mismatch_label"] = (
            "more_texture_than_peers" if mm >= 15 else
            "less_texture_than_peers" if mm <= -15 else "in_line_with_peers"
        )

    records = list(base.values())
    records.sort(key=lambda r: r["county_fips"])
    return records, mock_flags
