# Data Sources

> **LOCUS-v1** is created by **Joseph Barrow** ([@barrowjoseph](https://x.com/barrowjoseph/status/2067993371541492025))
> and **Denis Peskoff** ([@DenisPeskoff](https://x.com/DenisPeskoff)) —
> [LocalLaws/LOCUS-v1](https://huggingface.co/datasets/LocalLaws/LOCUS-v1). Other datasets credited in
> the table below. Civic Texture is independent and unaffiliated; datasets belong to their creators.


| Source | What it provides | Status in MVP |
| --- | --- | --- |
| **LOCUS-v1** (`LocalLaws/LOCUS-v1`, HuggingFace) | Local law chunks with header/content + LOCUS scores (opacity, paternalism, enforcement_discretion, problem_salience), `state`, `city`, `county`, `source_jurisdiction_type`, `function`, `topic`, `is_substantive` | **Real.** Sampled via the rows API in `build_sample`; full parquet via DuckDB+httpfs in `build_all`. |
| **us-atlas counties-10m / states-10m** (TopoJSON, unpkg CDN) | County polygons + 5-digit FIPS ids, state polygons | **Real.** Decoded to GeoJSON and used to build the `(state, county_name) → FIPS` crosswalk. |
| **ACS 5-year via CensusReporter** (`api.censusreporter.org`, **keyless**) | County demographics: population (B01003), income (B19013), poverty (B17001), education (B15003), tenure (B25003), home value/rent (B25077/B25064), foreign-born (B05002), race/ethnicity (B03002), citizenship-by-age (B05003), age (B01001) | **Real.** One bulk call per table (all counties), cached to `data/raw/acs_*.json`. |
| **County presidential returns 2008–2024** (`tonmcg/US_County_Level_Election_Results_08-24`, GitHub, **keyless**) | `dem_margin_2008…2024`, change/slope, shift labels | **Real.** Cached to `data/raw/elections_*.csv`. |
| **VAP / CVAP / turnout** | Representation & power metrics | **Real-derived.** VAP + CVAP from ACS **B05003** (sex × age × citizenship); turnout = real 2024 votes ÷ VAP. CVAP is the ACS-based proxy, not the Census special CVAP tab. |
| **kelvins/US-Cities-Database** (GitHub CSV, **keyless**) | city → county name crosswalk | **Real.** Maps LOCUS *city*-jurisdiction rows (county is null) up to their county, expanding coverage from 365 → ~2,000 counties. ~90% of city slugs match (93% by law-row volume); unmatched are logged, not silently dropped. |

## LOCUS field notes (verified against the live dataset)

- `state` is a **lowercase 2-letter** abbreviation (`"ca"`).
- `city` is a **slug** (`"kingcove"`); `county` is a slug (`"nevada_county"`).
- Rows split roughly **50/50** between `source_jurisdiction_type` `"cities"` and `"counties"`.
- For `cities` rows, `county` is **null**, so they're mapped to a county via the
  **kelvins/US-Cities-Database** crosswalk (`city → county name → FIPS`). A county's texture therefore
  aggregates both its county-jurisdiction code and its municipalities' codes. (Earlier builds dropped
  city rows, covering only 365 counties.)
- The four LOCUS scores are already **z-scored** (centered near 0, both signs).
- `county_fips` and `extracted_years` are **not** in LOCUS; FIPS is derived via the crosswalk, and the
  recency/year fields in the schema are reserved for future extraction.

## County → FIPS crosswalk

Built from the us-atlas county names + a state-FIPS→abbrev table. Matching:

1. Normalize the LOCUS county slug (strip `_county`/`_parish`/`_borough`/`_census_area`/…, drop
   non-letters), look up `(state, normalized_name)`.
2. **Fallback for consolidated governments** (`augusta-richmond_county`,
   `louisville_jefferson_county`, `wyandotte_county_-_unified_government`): test each county name in
   the state as a substring of the cleaned slug and take the longest match.

Unmatched county rows are dropped and the count is logged (no silent truncation).

## Reproducing

```bash
cd pipelines
uv sync
uv run python scripts/build_sample.py     # fast, national, mock demo/elections
uv run python scripts/build_all.py        # full LOCUS via DuckDB (heavy)
```

Outputs land in `apps/web/public/data/` (consumed by the web app) and `data/processed/`.
