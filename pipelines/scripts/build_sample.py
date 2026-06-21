"""Fast sample build: national LOCUS sample (HTTP) + geometry + real ACS demographics & elections.

    cd pipelines && uv run python scripts/build_sample.py

Outputs land in apps/web/public/data/. Override sample size with CT_SAMPLE_PAGES=N.
"""
from __future__ import annotations

import time

from civic_texture.build_metrics import aggregate, build_county_metrics
from civic_texture.config import SampleConfig
from civic_texture.export_frontend import export_all
from civic_texture.ingest_geo import build_geo, load_city_crosswalk, make_resolver
from civic_texture.ingest_locus import fetch_sample


def main() -> None:
    t0 = time.time()
    cfg = SampleConfig()
    print("Civic Texture — sample build")

    print("[1/5] geometry + FIPS crosswalk")
    geo = build_geo(decimals=cfg.coord_decimals)
    resolve = make_resolver(geo["crosswalk"], geo["by_state"], load_city_crosswalk())
    print(f"      {len(geo['counties_geojson']['features'])} counties, "
          f"{len(geo['states_geojson']['features'])} states")

    print("[2/5] LOCUS sample")
    rows = fetch_sample(cfg)

    print("[3/5] classify + aggregate")
    agg, cards, unmatched = aggregate(rows, resolve, geo["fips_meta"], cfg.cards_per_county)
    print(f"      {len(agg)} counties with data, {len(cards)} law cards, "
          f"{unmatched} unmatched county rows")

    print("[4/5] metrics + real demographics/elections + mismatch model")
    records, mock_flags, model_info = build_county_metrics(
        agg, geo["fips_meta"], cfg.seed, counties_geojson=geo["counties_geojson"])

    print("[5/5] export")
    sizes = export_all(
        counties_geojson=geo["counties_geojson"],
        states_geojson=geo["states_geojson"],
        records=records,
        cards=cards,
        source="build_sample",
        counts={"law_chunks_sampled": len(rows),
                "counties_total": len(geo["fips_meta"])},
        unmatched=unmatched,
        mock_flags=mock_flags,
        model_info=model_info,
    )
    for name, n in sizes.items():
        print(f"      {name:<24} {n/1024:8.1f} KB")
    print(f"done in {time.time() - t0:.1f}s — {len(records)} counties, {len(cards)} cards")


if __name__ == "__main__":
    main()
