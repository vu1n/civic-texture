# Civic Texture

> See the hidden grain of local law, power, and representation.
> *Who lives under the rules — and who writes them?*

An interactive civic-data explorer that maps the **texture** of local government in the U.S. —
ordinances, legal opacity, paternalism, enforcement discretion, housing restriction, public-order
law — and compares it to who lives there, who votes there, and who holds power.

The core question: **what do local laws reveal about how a place is actually governed, and how does
that compare to its residents, voters, and rule-makers?**

This is an MVP for exploration, journalism, and research. **It is not legal advice.** Classifier
results are *text matches*, not enforceability determinations. See [docs/CAVEATS.md](docs/CAVEATS.md).

---

## What's real (current build)

| Layer | Source | Status |
| --- | --- | --- |
| Local-law text + LOCUS scores | **LOCUS-v1** (HuggingFace) | ✅ real |
| County geometry + FIPS | **us-atlas** TopoJSON (Census-derived) | ✅ real |
| Theme classifiers (8 themes) | Keyword/regex weak labels | ✅ real |
| Demographics | **ACS 5-year** via CensusReporter (keyless) | ✅ real |
| Elections 2008–2024 | **tonmcg** county returns (keyless) | ✅ real |
| VAP / CVAP / turnout / Rule Without Voice | ACS **B05003** + real 2024 votes | ✅ real-derived |

Everything is keyless — no Census API key needed. If a fetch fails, the build falls back to
deterministic mock data and flags it `mock: true` in `metadata.json` (and the UI says so).

The **Mismatch Score** (actual law texture vs. expectation) is the centerpiece metric, now a real
**fitted-model residual**: a ridge OLS predicts `law_texture_score` from real ACS demographics +
2024 vote, and mismatch = actual − predicted (R² and coefficients in `metadata.json`). One honest
limit remains: CVAP is the ACS-derived proxy (not the Census special CVAP tab). Read mismatch as an
interpretable residual, not a causal claim.

---

## Quickstart

### 1. Build the data

```bash
cd pipelines
uv sync
uv run python scripts/build_sample.py     # quickest path: HTTP rows-API sample, no big download
```

This writes the static assets the app reads:

```
apps/web/public/data/{counties.geojson, states.geojson, county_metrics.json,
                      law_cards_sample.json, metadata.json}
```

**Recommended (full national coverage).** The HuggingFace rows API rate-limits hard, so the
sample build only reaches ~65–100 counties. For the complete set, download the LOCUS parquet
shards once and run the DuckDB build:

```bash
bash scripts/download_parquet.sh                      # ~1.77 GB → data/raw/locus/ (one-time)
uv run python scripts/build_all.py                    # classifies every county-jurisdiction row
# CT_PER_COUNTY=200 uv run python scripts/build_all.py   # cap rows/county for a faster run
```

**Coverage:** ~**2,089 counties** (most of the country). LOCUS county-jurisdiction text alone covers
only ~365; the rest come from mapping LOCUS **city**-jurisdiction code up to counties via the
kelvins city→county crosswalk (~90% of city slugs match). A county's texture then aggregates its
county code **and** its municipalities'. Counties with no LOCUS text still render as neutral "no data."

### 2. Run the web app

```bash
pnpm install
pnpm dev          # http://localhost:3000  (or: pnpm --filter @civic-texture/web dev)
```

---

## Using the explorer

- **Map layer** selector recolors the choropleth (Law/Housing/Enforcement/Morality Texture, Opacity,
  Paternalism, theme shares, Political Shift, Rule Without Voice, **Mismatch**).
- **Hover** a county for a quick read; **click** to open the detail panel (mismatch hero, texture
  profile, presidential trend, Rule Without Voice, demographics, top themes, flagged ordinance
  snippets).
- **Compare · Scatterplot** — pick any X/Y metrics or a preset; points colored by mismatch; click a
  point to open the county.
- **Law Search** — filter flagged ordinance snippets by theme chip or keyword (`ADU`, `curfew`,
  `good moral character`, …).
- Layer, selected county, and scatter axes are encoded in the URL for shareable links.

---

## Architecture

```
pipelines/   Python (uv) — LOCUS ingest, geometry decode, classifiers, metrics, exports
apps/web/    Next.js (App Router) + TypeScript + MapLibre GL + Zustand, Tailwind v4 tokens
data/        raw / interim / processed (gitignored); exports mirror to apps/web/public/data
docs/        DATA_SOURCES, METRICS, CAVEATS
```

The web app is **fully client-rendered over static JSON** in `public/data` — no backend, no API keys.
`pipelines/src/civic_texture/schemas.py` is the single source of truth for themes, the metric
registry, and score weights; it's emitted to `metadata.json` and the frontend renders from there.

See [docs/METRICS.md](docs/METRICS.md) for every score formula.

---

## Deployment

Because everything is static + client-side, it deploys cleanly to either host.

### Vercel (recommended — zero config)

```bash
# from repo root; the app lives in apps/web
vercel --cwd apps/web
# or in the dashboard: set Root Directory = apps/web, framework auto-detects Next.js
```

Commit `apps/web/public/data/*` (the generated exports are small) or run the pipeline in a build step.
Build command `next build`, output handled by Vercel automatically.

### Cloudflare Pages (static export)

Uncomment `output: 'export'` in `apps/web/next.config.mjs`, then:

```bash
pnpm --filter @civic-texture/web build      # emits apps/web/out
# Cloudflare Pages: Build command `pnpm --filter @civic-texture/web build`,
# Build output directory `apps/web/out`
```

(The app uses no server-side rendering or route handlers, so static export is lossless. For SSR-on-CF
instead, `@cloudflare/next-on-pages` also works.)

---

## Roadmap (spec phases)

- ✅ **Phase 1–2** — app shell, MapLibre choropleth, LOCUS → real county metrics + law cards
- ✅ **Phase 3** — real ACS demographics + county presidential returns 2008–2024 (keyless)
- ✅ **Phase 4** — CVAP-based representation (ACS B05003), Rule Without Voice
- ✅ **Phase 5** — fitted per-dimension mismatch models with CV; city→county expansion to ~2,089
  counties; cross-state border discontinuity. Remaining polish: richer search, lazy-loaded law cards.

## Credits

- **LOCUS-v1** local-law dataset — created by **Joseph Barrow** ([@barrowjoseph](https://x.com/barrowjoseph/status/2067993371541492025)) and **Denis Peskoff** ([@DenisPeskoff](https://x.com/DenisPeskoff)); [LocalLaws/LOCUS-v1](https://huggingface.co/datasets/LocalLaws/LOCUS-v1) on HuggingFace.
- County/state geometry — [us-atlas](https://github.com/topojson/us-atlas) (U.S. Census TIGER).
- City → county crosswalk — [kelvins/US-Cities-Database](https://github.com/kelvins/US-Cities-Database).
- Demographics — U.S. Census Bureau **ACS 5-year**, via the [CensusReporter](https://censusreporter.org) API.
- County presidential returns 2008–2024 — [tonmcg/US_County_Level_Election_Results](https://github.com/tonmcg/US_County_Level_Election_Results_08-24).

Civic Texture is an independent exploration and is not affiliated with or endorsed by the dataset
authors. All datasets remain the property of their respective creators.

## Principle

This product never ranks people or communities. It ranks and compares **legal text, governing
systems, representation structures, policy burdens, and the mismatch between residents and
rule-makers**. Laws have texture. Power has texture. Civic life has texture. Make it visible.
