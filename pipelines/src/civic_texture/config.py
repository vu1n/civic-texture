"""Paths and tunables for the pipeline."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# pipelines/src/civic_texture/config.py -> repo root is 3 parents up from src/
REPO_ROOT = Path(__file__).resolve().parents[3]
DATA = REPO_ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
WEB_DATA = REPO_ROOT / "apps" / "web" / "public" / "data"

# Data source endpoints.
US_ATLAS_COUNTIES = "https://unpkg.com/us-atlas@3/counties-10m.json"
US_ATLAS_STATES = "https://unpkg.com/us-atlas@3/states-10m.json"
LOCUS_DATASET = "LocalLaws/LOCUS-v1"
LOCUS_ROWS_API = "https://datasets-server.huggingface.co/rows"
LOCUS_INFO_API = "https://datasets-server.huggingface.co/info"
LOCUS_PARQUET_API = "https://huggingface.co/api/datasets/LocalLaws/LOCUS-v1/parquet"
LOCUS_TOTAL_ROWS = 2_211_516  # fallback if /info is unavailable


@dataclass
class SampleConfig:
    """Knobs for the fast `build_sample` path (HTTP rows API)."""

    n_pages: int = 1000         # offset pages spread across the dataset
    page_len: int = 100         # max rows per request (HF cap)
    max_workers: int = 4        # concurrent fetches (gentle: API throttles at higher)
    coord_decimals: int = 4     # geometry rounding for export size
    cards_per_county: int = 6   # top flagged law cards kept per county (bounds export size)
    min_laws_for_metrics: int = 5  # counties with fewer sampled laws are still kept but flagged
    mock_demographics: bool = True
    seed: int = 1789            # base seed for deterministic mock data

    def __post_init__(self) -> None:
        # Env overrides so a heavier sample can be requested without code edits.
        self.n_pages = int(os.environ.get("CT_SAMPLE_PAGES", self.n_pages))


for _d in (RAW, INTERIM, PROCESSED, WEB_DATA):
    _d.mkdir(parents=True, exist_ok=True)
