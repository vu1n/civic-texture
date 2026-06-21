"""Full build: stream the entire LOCUS dataset via DuckDB + httpfs.

    cd pipelines && uv run python scripts/build_all.py

Heavy (≈1.8GB read from local shards). Demographics come from real ACS 5-year (CensusReporter,
keyless) and elections from real county returns 2008–2024 (tonmcg); both cached in data/raw/.
The full read has no contiguous-slice sampling bias.
"""
from __future__ import annotations

import os
import time

from civic_texture.build_metrics import aggregate, build_county_metrics
from civic_texture.config import SampleConfig
from civic_texture.export_frontend import export_all
from civic_texture.ingest_geo import build_geo, load_city_crosswalk, make_resolver
from civic_texture.ingest_locus import iter_full


def main() -> None:
    t0 = time.time()
    cfg = SampleConfig()
    per_county = int(os.environ.get("CT_PER_COUNTY", 200))  # 0 = every county row
    print(f"Civic Texture — FULL build (parquet via DuckDB, <= {per_county or '∞'} rows/county)")

    print("[1/5] geometry + FIPS + city→county crosswalk")
    geo = build_geo(decimals=cfg.coord_decimals)
    resolve = make_resolver(geo["crosswalk"], geo["by_state"], load_city_crosswalk())

    print("[2/5] read parquet + classify + aggregate (this takes a while)")
    seen = 0

    def all_rows():
        nonlocal seen
        for batch in iter_full(batch_size=100_000, sample_per_county=per_county):
            seen += len(batch)
            print(f"      {seen:,} county rows classified…", flush=True)
            yield from batch

    agg, cards, unmatched = aggregate(all_rows(), resolve, geo["fips_meta"], cfg.cards_per_county)
    print(f"      {len(agg)} counties with data, {len(cards)} cards, {unmatched} unmatched")

    print("[3/5] metrics + real demographics/elections + mismatch model")
    records, mock_flags, model_info = build_county_metrics(
        agg, geo["fips_meta"], cfg.seed, counties_geojson=geo["counties_geojson"])

    print("[4/5] export")
    sizes = export_all(
        counties_geojson=geo["counties_geojson"],
        states_geojson=geo["states_geojson"],
        records=records,
        cards=cards,
        source="build_all",
        counts={"law_chunks_sampled": seen, "counties_total": len(geo["fips_meta"])},
        unmatched=unmatched,
        mock_flags=mock_flags,
        model_info=model_info,
    )
    for name, n in sizes.items():
        print(f"      {name:<24} {n/1024:8.1f} KB")
    print(f"[5/5] done in {time.time() - t0:.1f}s — {len(records)} counties")


if __name__ == "__main__":
    main()
