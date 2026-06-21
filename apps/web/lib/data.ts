// Loads the static exports and joins county metrics into the GeoJSON so MapLibre can color
// by ['get', metricKey]. All client-side over /public/data (works on Vercel and static hosts).

import type { CountyMetric, LawCard, Metadata } from "./types";

export interface GeoFeatureCollection {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    id?: string;
    properties: Record<string, number | string | null>;
    geometry: unknown;
  }>;
}

export interface AppData {
  meta: Metadata;
  metrics: CountyMetric[];
  metricsByFips: Map<string, CountyMetric>;
  cards: LawCard[];
  counties: GeoFeatureCollection;
  states: GeoFeatureCollection;
}

const base = "/data";

async function getJSON<T>(path: string): Promise<T> {
  // Default caching = HTTP revalidation: fast on repeat loads, but picks up a data rebuild
  // (force-cache would pin the first fetch forever and miss new pipeline output).
  const res = await fetch(`${base}/${path}`);
  if (!res.ok) throw new Error(`Failed to load ${path}: ${res.status}`);
  return res.json() as Promise<T>;
}

export async function loadAll(): Promise<AppData> {
  const [meta, metrics, cards, counties, states] = await Promise.all([
    getJSON<Metadata>("metadata.json"),
    getJSON<CountyMetric[]>("county_metrics.json"),
    getJSON<LawCard[]>("law_cards_sample.json"),
    getJSON<GeoFeatureCollection>("counties.geojson"),
    getJSON<GeoFeatureCollection>("states.geojson"),
  ]);

  const metricsByFips = new Map<string, CountyMetric>();
  for (const m of metrics) metricsByFips.set(m.county_fips, m);

  // Merge metric values into county feature properties for choropleth + tooltip.
  const copyKeys = new Set<string>([
    ...meta.metrics.map((m) => m.key),
    "dem_margin_2024",
    "law_count",
    "border_texture_gap",
    "housing_border_gap",
    "enforcement_border_gap",
    "morality_border_gap",
  ]);
  for (const f of counties.features) {
    const fips = String(f.properties.county_fips ?? f.id ?? "");
    const rec = metricsByFips.get(fips);
    if (!rec) continue;
    for (const k of copyKeys) {
      const v = rec[k];
      if (v !== undefined && v !== null) f.properties[k] = v as number | string;
    }
  }

  return { meta, metrics, metricsByFips, cards, counties, states };
}

// Top theme for a county record (highest theme share). Returns {key,label,share}.
export function topTheme(meta: Metadata, rec: CountyMetric): { key: string; label: string; share: number } | null {
  let best: { key: string; label: string; share: number } | null = null;
  for (const t of meta.themes) {
    const share = rec[`${t.key}_share`];
    if (typeof share === "number" && (!best || share > best.share)) {
      best = { key: t.key, label: t.label, share };
    }
  }
  return best;
}

// A sensible default selection: county with the most sampled law chunks.
export function defaultFips(metrics: CountyMetric[]): string | null {
  if (!metrics.length) return null;
  let best = metrics[0];
  for (const m of metrics) if (m.law_count > best.law_count) best = m;
  return best.county_fips;
}
