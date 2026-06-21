// Color/format engine. Adapts the design's three ramps (sequential purple, diverging
// teal↔magenta for mismatch, red↔blue for political lean) to the real metric keys, with
// data-derived domains (trimmed to p2–p98 so outliers don't wash out the choropleth).

import type { CountyMetric, Metadata } from "./types";

export const RAMP_SEQ = ["#eef0f4", "#cfcae8", "#a99fd6", "#7c6cc0", "#4a3b8f"];
export const RAMP_DIV = ["#2f8f7a", "#7cc3b1", "#cfe0dd", "#ecd9e1", "#e58fb0", "#cc2f63"];
export const RAMP_SHIFT = ["#b23b2e", "#e0a59b", "#eef0f4", "#9cb6d8", "#2f5d99"];
export const NO_DATA = "#d7dbe6"; // slightly distinct from the map's #e4e7ef backdrop

export const POLITICAL_COLORS: Record<string, string> = {
  blue_stable: "#2f5d99",
  blue_shifting: "#6f9fd0",
  red_stable: "#b23b2e",
  red_shifting: "#d79084",
  swing: "#8a7fb5",
  mixed: "#9298b4",
  low_data: "#c7ccda",
};

export const POLITICAL_LABELS: Record<string, string> = {
  blue_stable: "Blue · stable",
  blue_shifting: "Shifting blue",
  red_stable: "Red · stable",
  red_shifting: "Shifting red",
  swing: "Swing",
  mixed: "Mixed",
  low_data: "Low data",
};

type Scale = "seq" | "div" | "shift" | "categorical";

// Cross-state border-discontinuity layers (per dimension). dim = the texture score they compare.
export const BORDER_LAYERS: Record<string, { label: string; dim: string }> = {
  border_texture_gap: { label: "Border · Law", dim: "law_texture_score" },
  housing_border_gap: { label: "Border · Housing", dim: "housing_texture_score" },
  enforcement_border_gap: { label: "Border · Enforcement", dim: "enforcement_texture_score" },
  morality_border_gap: { label: "Border · Morality", dim: "morality_texture_score" },
};

export function scaleFor(key: string): Scale {
  if (key === "political_shift_label") return "categorical";
  if (key === "mismatch_score" || key in BORDER_LAYERS) return "div";
  if (key.startsWith("dem_margin")) return "shift";
  return "seq";
}

export function rampFor(key: string): string[] {
  const s = scaleFor(key);
  return s === "div" ? RAMP_DIV : s === "shift" ? RAMP_SHIFT : RAMP_SEQ;
}

function hexToRgb(h: string): [number, number, number] {
  return [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
}

const clamp01 = (v: number) => Math.max(0, Math.min(1, v));

export function interp(stops: string[], t: number): string {
  t = clamp01(t);
  const seg = t * (stops.length - 1);
  let i = Math.floor(seg);
  if (i >= stops.length - 1) i = stops.length - 2;
  const f = seg - i;
  const a = hexToRgb(stops[i]);
  const b = hexToRgb(stops[i + 1]);
  return `rgb(${Math.round(a[0] + (b[0] - a[0]) * f)},${Math.round(a[1] + (b[1] - a[1]) * f)},${Math.round(a[2] + (b[2] - a[2]) * f)})`;
}

// ---- domains (trimmed) -------------------------------------------------------
const domainCache = new Map<string, [number, number]>();

export function domainFor(records: CountyMetric[], key: string): [number, number] {
  if (domainCache.has(key)) return domainCache.get(key)!;
  const vals = records
    .map((r) => r[key])
    .filter((v): v is number => typeof v === "number" && Number.isFinite(v))
    .sort((a, b) => a - b);
  let lo = 0;
  let hi = 1;
  if (vals.length) {
    const p = (q: number) => vals[Math.min(vals.length - 1, Math.max(0, Math.round(q * (vals.length - 1))))];
    lo = p(0.02);
    hi = p(0.98);
    if (lo === hi) {
      lo = vals[0];
      hi = vals[vals.length - 1];
    }
    if (lo === hi) hi = lo + 1;
  }
  const out: [number, number] = [lo, hi];
  domainCache.set(key, out);
  return out;
}

export function clearDomainCache() {
  domainCache.clear();
}

function norm(key: string, v: number, domain: [number, number]): number {
  const s = scaleFor(key);
  if (s === "div" || s === "shift") {
    const m = Math.max(Math.abs(domain[0]), Math.abs(domain[1])) || 1;
    return clamp01((v + m) / (2 * m));
  }
  return clamp01((v - domain[0]) / (domain[1] - domain[0] || 1));
}

export function colorForValue(records: CountyMetric[], key: string, v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(v as number)) return NO_DATA;
  return interp(rampFor(key), norm(key, v as number, domainFor(records, key)));
}

export function legendGradient(key: string): string {
  return `linear-gradient(90deg, ${rampFor(key).join(", ")})`;
}

// ---- MapLibre paint expressions ---------------------------------------------
export function choroplethPaint(records: CountyMetric[], key: string): unknown {
  if (scaleFor(key) === "categorical") {
    const match: unknown[] = ["match", ["get", key]];
    for (const [label, color] of Object.entries(POLITICAL_COLORS)) {
      match.push(label, color);
    }
    match.push(NO_DATA);
    return ["case", ["has", key], match, NO_DATA];
  }
  const ramp = rampFor(key);
  const [lo, hi] = domainFor(records, key);
  const s = scaleFor(key);
  let v0 = lo;
  let v1 = hi;
  if (s === "div" || s === "shift") {
    const m = Math.max(Math.abs(lo), Math.abs(hi)) || 1;
    v0 = -m;
    v1 = m;
  }
  const expr: unknown[] = ["interpolate", ["linear"], ["get", key]];
  const n = ramp.length;
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    expr.push(v0 + (v1 - v0) * t, ramp[i]);
  }
  return ["case", ["has", key], expr, NO_DATA];
}

// ---- formatting -------------------------------------------------------------
export function kfmt(n: number): string {
  if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(Math.abs(n) >= 1e7 ? 0 : 1) + "M";
  if (Math.abs(n) >= 1e3) return Math.round(n / 1e3) + "k";
  return "" + Math.round(n);
}

const PCT_KEYS = new Set([
  "renter_share", "homeowner_share", "college_attainment_rate", "poverty_rate",
  "foreign_born_share", "cvap_share", "turnout_rate", "governed_vs_voting_gap",
  "renter_representation_gap", "minority_cvap_gap", "white_share", "black_share",
  "hispanic_share", "asian_share", "under_18_share", "over_65_share",
  "public_order_share", "zoning_share", "morality_vice_share",
]);
const SHARE_THEME_SUFFIX = "_share";
const DOLLAR_KEYS = new Set(["median_home_value", "median_income"]);

export function formatMetric(key: string, v: number | string | null | undefined): string {
  if (v === null || v === undefined || v === "") return "—";
  if (key === "political_shift_label") return POLITICAL_LABELS[v as string] ?? (v as string);
  if (typeof v !== "number") return String(v);
  if (key === "mismatch_score" || key in BORDER_LAYERS) return (v > 0 ? "+" : "") + Math.round(v);
  if (key === "dem_margin_2024" || key.startsWith("dem_margin")) {
    if (key.includes("change") || key.includes("slope")) return (v > 0 ? "+" : "") + Math.round(v);
    return (v > 0 ? "D+" : "R+") + Math.abs(Math.round(v));
  }
  if (DOLLAR_KEYS.has(key)) return "$" + kfmt(v);
  if (key.startsWith("mean_")) return v.toFixed(2);
  if (PCT_KEYS.has(key) || key.endsWith(SHARE_THEME_SUFFIX)) return Math.round(v * 100) + "%";
  if (key === "population" || key === "total_population") return kfmt(v);
  if (key === "law_count" || key === "substantive_law_count") return String(Math.round(v));
  if (key.endsWith("_score")) return String(Math.round(v));
  return String(Math.round(v * 10) / 10);
}

// Layer dropdown: real metric registry, with political_shift_label folded into a single
// "Political Shift" entry backed by the numeric dem_margin_2024 (shift ramp).
export function layerOptions(meta: Metadata): { key: string; label: string }[] {
  const out: { key: string; label: string }[] = [];
  for (const m of meta.metrics) {
    if (m.key === "political_shift_label") continue;
    if (m.key === "dem_margin_2024") {
      out.push({ key: "dem_margin_2024", label: "Political Shift" });
      continue;
    }
    out.push({ key: m.key, label: m.label });
  }
  // Derived border layers (computed in features.py, not in the metric registry).
  for (const key of Object.keys(BORDER_LAYERS)) out.push({ key, label: BORDER_LAYERS[key].label });
  return out;
}

export function metricLabel(meta: Metadata, key: string): string {
  if (key === "dem_margin_2024") return "Political Shift";
  if (key in BORDER_LAYERS) return BORDER_LAYERS[key].label;
  const m = meta.metrics.find((x) => x.key === key);
  if (m) return m.label;
  const a = meta.scatter_axes.find((x) => x.key === key);
  return a?.label ?? key;
}

export function metricSub(meta: Metadata, key: string): string {
  if (key in BORDER_LAYERS) {
    const dim = BORDER_LAYERS[key].label.replace("Border · ", "").toLowerCase();
    return `A county's ${dim} texture minus its cross-state neighbors' — where the state line is a legal seam.`;
  }
  const m = meta.metrics.find((x) => x.key === key);
  return m?.desc ?? "";
}
