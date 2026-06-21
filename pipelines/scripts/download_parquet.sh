#!/usr/bin/env bash
# Download all LOCUS-v1 parquet shards to data/raw/locus/ (parallel, resumable).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/data/raw/locus"
mkdir -p "$OUT"

URLS=$(curl -sSL -m 30 "https://huggingface.co/api/datasets/LocalLaws/LOCUS-v1/parquet" \
  | python3 -c "import sys,json;[print(u) for u in json.load(sys.stdin)['default']['train']]")

i=0
pids=()
for u in $URLS; do
  dest="$OUT/$i.parquet"
  # -C - resumes partial downloads; skip if already complete-ish (>200MB).
  if [ -f "$dest" ] && [ "$(stat -f%z "$dest" 2>/dev/null || echo 0)" -gt 209715200 ]; then
    echo "skip $i (exists)"
  else
    ( curl -sSL -m 1200 -C - "$u" -o "$dest" && echo "done $i ($(stat -f%z "$dest") bytes)" ) &
    pids+=($!)
  fi
  i=$((i+1))
done

echo "launched downloads for $i shards"
for p in "${pids[@]:-}"; do [ -n "$p" ] && wait "$p" || true; done
echo "ALL PARQUET DOWNLOADS COMPLETE"
ls -la "$OUT"