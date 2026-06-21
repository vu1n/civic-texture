"""Aggregate classified law chunks to counties and compute all derived metrics.

Pure-Python (no numpy). All composite scores are percentile-based across the counties in the
build, so they are relative to this build's universe.
"""
from __future__ import annotations

from collections import defaultdict

from .classify_laws import classify_to_dict
from .ingest_acs import generate_mock_demographics
from .ingest_elections import generate_mock_elections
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

    # --- mock demographics + elections (urbanicity anchored to real law-count percentile) ---
    law_pct = pct_rank({f: base[f]["law_count"] for f in fipses})
    for fips in fipses:
        demo = generate_mock_demographics(fips, seed, urban_hint=law_pct[fips])
        elect = generate_mock_elections(fips, demo, seed)
        rec = base[fips]
        rec.update(elect)
        # Power/representation (mock + derived).
        pop = demo["population"]
        vap = int(pop * (1 - demo["under_18_share"]))
        cvap = int(vap * (1 - 0.5 * demo["foreign_born_share"]))
        import random
        rr = random.Random(seed ^ (int(fips) * 11 & 0xFFFFFFFF))
        turnout = round(min(0.85, max(0.25, 0.42 + 0.25 * demo["college_attainment_rate"] + rr.gauss(0, 0.05))), 3)
        rec.update({
            "total_population": pop,
            "voting_age_population": vap,
            "citizen_voting_age_population": cvap,
            "cvap_share": round(cvap / pop, 4) if pop else None,
            "turnout_rate": turnout,
            "registered_voter_rate": round(min(0.95, turnout + 0.18 + rr.gauss(0, 0.03)), 3),
            "governed_vs_voting_gap": round(1 - cvap / pop, 4) if pop else None,
            "renter_representation_gap": round(demo["renter_share"] * (1 - turnout), 4),
            "minority_cvap_gap": round((1 - demo["white_share"]) * demo["foreign_born_share"], 4),
        })
        # Strip latent helpers, merge public demo fields.
        for k, v in demo.items():
            if not k.startswith("_"):
                rec[k] = v
        rec["_urban"] = demo["_urban"]
        rec["_income_factor"] = demo["_income_factor"]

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
    for fips in fipses:
        proxy_raw[fips] = (0.30 * home_pct[fips] + 0.25 * edu_pct[fips] + 0.20 * renter_pct[fips]
                           + 0.15 * pop_pct[fips] + 0.10 * (1 - pov_pct[fips]))
    proxy_pct = pct_rank(proxy_raw)
    law_pct = pct_rank({f: base[f]["law_texture_score"] for f in fipses})
    for fips in fipses:
        mm = round((law_pct[fips] - proxy_pct[fips]) * 100, 1)
        base[fips]["mismatch_score"] = mm
        base[fips]["mismatch_label"] = (
            "more_texture_than_peers" if mm >= 15 else
            "less_texture_than_peers" if mm <= -15 else "in_line_with_peers"
        )

    records = list(base.values())
    records.sort(key=lambda r: r["county_fips"])
    return records
