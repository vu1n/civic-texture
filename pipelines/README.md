# Civic Texture — Data Pipeline

Turns **LOCUS-v1** local-law text + **us-atlas** county geometry (+ mock demographics/elections
in the MVP) into the static assets the web app reads from `apps/web/public/data/`.

## Setup

```bash
cd pipelines
uv sync
```

## Build

```bash
uv run python scripts/build_sample.py   # fast: national HTTP sample + mock demo/elections
uv run python scripts/build_all.py      # full: stream all LOCUS via DuckDB+httpfs (heavy)
```

`CT_SAMPLE_PAGES=1200 uv run python scripts/build_sample.py` pulls a larger sample.

## Outputs (`apps/web/public/data/`)

| File | Contents |
| --- | --- |
| `counties.geojson` | All US county polygons + `county_fips`, `state`, `county_name` |
| `states.geojson` | State polygons (drawn as boundary lines) |
| `county_metrics.json` | One flat record per county with data: law aggregates, texture scores, mock demographics/elections/power, Rule-Without-Voice, mismatch |
| `law_cards_sample.json` | Top flagged ordinance snippets per county |
| `metadata.json` | Themes, metric registry + legend stats, scatter axes, score weights, caveats, build flags |

## Module map

| Module | Role |
| --- | --- |
| `schemas.py` | **Source of truth** — themes, metric registry, score weights, FIPS tables, caveats |
| `ingest_geo.py` | Download + decode us-atlas TopoJSON (pure Python), build the FIPS crosswalk |
| `ingest_locus.py` | Sample (rows API) and full (DuckDB+httpfs) LOCUS readers |
| `classify_laws.py` | Keyword/regex theme classifiers (weak labels) |
| `ingest_acs.py` / `ingest_elections.py` | Mock demographics/elections (real ingestion stubbed for Phase 3) |
| `build_metrics.py` | Aggregate to counties, percentile scoring, composites, power, mismatch |
| `export_frontend.py` | Write the five static assets above |

See `../docs/METRICS.md`, `../docs/DATA_SOURCES.md`, and `../docs/CAVEATS.md`.
