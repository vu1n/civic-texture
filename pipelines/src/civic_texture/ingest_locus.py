"""LOCUS-v1 ingestion.

`build_sample` -> fetch_sample(): broad national sample via the HF rows API (fast, no parquet).
`build_all`   -> iter_full(): stream the full dataset via DuckDB + httpfs over the parquet files.

Only `source_jurisdiction_type == "counties"` rows carry a county; city rows (county is null)
cannot be placed on the county map and are skipped.
"""
from __future__ import annotations

import concurrent.futures as cf
import random
import threading
import time

import httpx

from . import config

_KEEP = ("header", "content", "is_substantive", "function", "topic",
         "source_jurisdiction_type", "state", "city", "county",
         "enforcement_discretion", "opacity", "paternalism", "problem_salience")


def _total_rows(client: httpx.Client) -> int:
    try:
        r = client.get(config.LOCUS_INFO_API,
                       params={"dataset": config.LOCUS_DATASET, "config": "default"})
        r.raise_for_status()
        di = r.json()["dataset_info"]["default"]
        return int(di["splits"]["train"]["num_examples"])
    except Exception:
        return config.LOCUS_TOTAL_ROWS


_stats = {"ok": 0, "rate_limited": 0, "errors": 0}
_stats_lock = threading.Lock()


def _fetch_page(client: httpx.Client, offset: int, length: int, max_tries: int = 7) -> list[dict]:
    """Fetch one page with backoff that honors Retry-After on 429s (the API throttles)."""
    params = {"dataset": config.LOCUS_DATASET, "config": "default", "split": "train",
              "offset": offset, "length": length}
    for attempt in range(max_tries):
        try:
            r = client.get(config.LOCUS_ROWS_API, params=params, timeout=45)
            if r.status_code == 429:
                with _stats_lock:
                    _stats["rate_limited"] += 1
                wait = float(r.headers.get("Retry-After", 0)) or min(30, 2 ** attempt)
                time.sleep(wait + random.uniform(0, 1.0))
                continue
            r.raise_for_status()
            out = []
            for item in r.json().get("rows", []):
                row = item["row"]
                if row.get("source_jurisdiction_type") == "counties" and row.get("county"):
                    out.append({k: row.get(k) for k in _KEEP})
            with _stats_lock:
                _stats["ok"] += 1
            return out
        except Exception:
            if attempt == max_tries - 1:
                with _stats_lock:
                    _stats["errors"] += 1
                return []
            time.sleep(min(20, 2 ** attempt) + random.uniform(0, 1.0))
    return []


def fetch_sample(cfg: config.SampleConfig) -> list[dict]:
    """Pull county-type law chunks spread across the dataset."""
    with httpx.Client(timeout=60) as client:
        total = _total_rows(client)
        # Even spread of offsets; contiguous-slice bias is documented in CAVEATS.md.
        step = max(1, total // cfg.n_pages)
        offsets = list(range(0, total, step))[: cfg.n_pages]
        print(f"  fetching {len(offsets)} pages x {cfg.page_len} rows across {total:,} rows "
              f"({cfg.max_workers} workers)")
        rows: list[dict] = []
        seen_fips: set[str] = set()
        with cf.ThreadPoolExecutor(max_workers=cfg.max_workers) as ex:
            futs = {ex.submit(_fetch_page, client, off, cfg.page_len): off for off in offsets}
            done = 0
            for fut in cf.as_completed(futs):
                page = fut.result()
                rows.extend(page)
                for r in page:
                    seen_fips.add((r.get("state"), r.get("county")))
                done += 1
                if done % 50 == 0 or done == len(offsets):
                    print(f"    {done}/{len(offsets)} pages, {len(rows):,} county rows, "
                          f"~{len(seen_fips)} distinct (state,county), "
                          f"ok={_stats['ok']} 429s={_stats['rate_limited']} err={_stats['errors']}")
    return rows


def _parquet_source() -> str:
    """Return a DuckDB read_parquet() source: local shards if downloaded, else remote httpfs."""
    local = sorted(config.RAW.glob("locus/*.parquet"))
    if local:
        return "read_parquet([" + ", ".join(f"'{p}'" for p in local) + "])"
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        files = client.get(config.LOCUS_PARQUET_API).json()["default"]["train"]
    return "read_parquet([" + ", ".join(f"'{f}'" for f in files) + "])"


def iter_full(batch_size: int = 50_000, sample_per_county: int = 200):
    """Yield batches of county-type rows from the full parquet set via DuckDB.

    Uses local shards in data/raw/locus/ when present (download_parquet.sh), else httpfs.
    A *stratified* sample of up to `sample_per_county` deterministically-ordered rows per
    (state, county) keeps classification bounded while covering every county nationally and
    avoiding the contiguous-slice bias of the rows-API sampler. Set sample_per_county<=0 for all.
    """
    import duckdb

    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    cols = ", ".join(_KEEP)
    src = _parquet_source()
    # County-jurisdiction rows (county slug) + city-jurisdiction rows (mapped to county via the
    # city crosswalk downstream). Stratified cap is per jurisdiction (county OR city) so totals
    # stay bounded; per-county metrics aggregate all of a county's municipalities.
    where = ("(source_jurisdiction_type = 'counties' AND county IS NOT NULL) OR "
             "(source_jurisdiction_type = 'cities' AND city IS NOT NULL)")
    if sample_per_county and sample_per_county > 0:
        sql = (
            f"SELECT {cols} FROM ("
            f"  SELECT {cols}, row_number() OVER ("
            f"    PARTITION BY state, COALESCE(county, city) ORDER BY hash(header || content)"
            f"  ) AS _rn FROM {src} WHERE {where}"
            f") WHERE _rn <= {sample_per_county}"
        )
    else:
        sql = f"SELECT {cols} FROM {src} WHERE {where}"
    rel = con.execute(sql)
    names = [d[0] for d in rel.description]
    while True:
        chunk = rel.fetchmany(batch_size)
        if not chunk:
            break
        yield [dict(zip(names, row)) for row in chunk]
