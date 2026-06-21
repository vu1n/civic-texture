"use client";

import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useMemo, useRef, useState } from "react";
import type { AppData } from "@/lib/data";
import { topTheme } from "@/lib/data";
import {
  BORDER_LAYERS,
  choroplethPaint,
  colorForValue,
  domainFor,
  formatMetric,
  legendGradient,
  metricLabel,
  metricSub,
  scaleFor,
  POLITICAL_COLORS,
  POLITICAL_LABELS,
} from "@/lib/metrics";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

interface HoverState {
  fips: string;
  x: number;
  y: number;
}

export default function MapView({ data }: { data: AppData }) {
  const mapRef = useRef<maplibregl.Map | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const readyRef = useRef(false);
  const [hover, setHover] = useState<HoverState | null>(null);
  const [links, setLinks] = useState<{ mid: [number, number]; delta: number }[]>([]);
  const [, setMoveTick] = useState(0);

  const layer = useStore((s) => s.layer);
  const selectedFips = useStore((s) => s.selectedFips);
  const setSelected = useStore((s) => s.setSelected);
  const setHovered = useStore((s) => s.setHovered);

  // county centroids (for fly-to + border connector lines)
  const centroids = useMemo(() => {
    const m = new Map<string, [number, number]>();
    for (const f of data.counties.features) {
      const g = f.geometry as { type: string; coordinates: number[][][] | number[][][][] } | null;
      if (!g) continue;
      const polys = (g.type === "MultiPolygon" ? g.coordinates : [g.coordinates]) as number[][][][];
      let sx = 0, sy = 0, n = 0;
      for (const poly of polys) for (const [x, y] of poly[0]) { sx += x; sy += y; n++; }
      if (n) m.set(String(f.properties.county_fips ?? f.id), [sx / n, sy / n]);
    }
    return m;
  }, [data]);

  // ---- init map once ----
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: { version: 8, sources: {}, layers: [] },
      center: [-96, 38],
      zoom: 3.2,
      minZoom: 2.4,
      maxZoom: 9,
      attributionControl: false,
      dragRotate: false,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-left");
    mapRef.current = map;

    map.on("load", () => {
      map.addSource("counties", { type: "geojson", data: data.counties as never });
      map.addSource("states", { type: "geojson", data: data.states as never });

      map.addLayer({
        id: "county-fill",
        type: "fill",
        source: "counties",
        paint: {
          "fill-color": choroplethPaint(data.metrics, useStore.getState().layer) as never,
          "fill-opacity": 0.92,
          "fill-color-transition": { duration: 350 } as never,
        },
      });
      map.addLayer({
        id: "county-outline",
        type: "line",
        source: "counties",
        paint: { "line-color": "#ffffff", "line-width": 0.3, "line-opacity": 0.5 },
      });
      map.addLayer({
        id: "state-line",
        type: "line",
        source: "states",
        paint: { "line-color": "#b8bdcc", "line-width": 0.8 },
      });
      map.addLayer({
        id: "county-selected",
        type: "line",
        source: "counties",
        paint: { "line-color": C.navy, "line-width": 2.2 },
        filter: ["==", ["get", "county_fips"], useStore.getState().selectedFips ?? "__none__"],
      });

      // state-line seam network: every cross-state adjacency drawn + colored by texture jump.
      map.addSource("seams", { type: "geojson", data: { type: "FeatureCollection", features: [] } as never });
      map.addLayer({
        id: "seams",
        type: "line",
        source: "seams",
        layout: { visibility: "none", "line-cap": "round" },
        paint: { "line-color": ["get", "color"], "line-width": ["get", "width"], "line-opacity": 0.85 },
      }, "county-selected");

      // cross-state border highlight: neighbor outlines + connector lines (under the selected outline)
      map.addSource("border-links", { type: "geojson", data: { type: "FeatureCollection", features: [] } as never });
      map.addLayer({
        id: "county-neighbors",
        type: "line",
        source: "counties",
        paint: { "line-color": "#c8851b", "line-width": 1.8, "line-opacity": 0.95 },
        filter: ["in", ["get", "county_fips"], ["literal", []]],
      }, "county-selected");
      map.addLayer({
        id: "border-links",
        type: "line",
        source: "border-links",
        paint: { "line-color": "#c8851b", "line-width": 1.6, "line-dasharray": [2, 1], "line-opacity": 0.9 },
      }, "county-selected");
      map.addLayer({
        id: "county-hover",
        type: "line",
        source: "counties",
        paint: { "line-color": C.navy, "line-width": 1, "line-opacity": 0.55 },
        filter: ["==", ["get", "county_fips"], "__none__"],
      }, "county-selected");

      map.fitBounds([[-125, 24], [-66.5, 49.5]], { padding: 24, duration: 0 });
      readyRef.current = true;
      map.on("move", () => setMoveTick((t) => (t + 1) % 1_000_000)); // reproject overlay labels

      map.on("mousemove", "county-fill", (e) => {
        const f = e.features?.[0];
        const fips = f?.properties?.county_fips as string | undefined;
        map.getCanvas().style.cursor = fips && data.metricsByFips.has(fips) ? "pointer" : "";
        if (fips && data.metricsByFips.has(fips)) {
          setHover({ fips, x: e.point.x, y: e.point.y });
          setHovered(fips);
        } else {
          setHover(null);
          setHovered(null);
        }
      });
      map.on("mouseleave", "county-fill", () => {
        map.getCanvas().style.cursor = "";
        setHover(null);
        setHovered(null);
      });
      map.on("click", "county-fill", (e) => {
        const fips = e.features?.[0]?.properties?.county_fips as string | undefined;
        if (fips && data.metricsByFips.has(fips)) setSelected(fips);
      });
    });

    return () => {
      map.remove();
      mapRef.current = null;
      readyRef.current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data]);

  // ---- recolor on layer change ----
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current || !map.getLayer("county-fill")) return;
    map.setPaintProperty("county-fill", "fill-color", choroplethPaint(data.metrics, layer) as never);
  }, [layer, data.metrics]);

  // ---- selection: outline, cross-state neighbor links, gentle fly-to ----
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current || !map.getLayer("county-selected")) return;
    map.setFilter("county-selected", ["==", ["get", "county_fips"], selectedFips ?? "__none__"]);

    const rec = selectedFips ? data.metricsByFips.get(selectedFips) : null;
    const neighbors = rec?.cross_state_neighbors ?? [];
    const self = selectedFips ? centroids.get(selectedFips) : null;
    const dim = BORDER_LAYERS[layer]?.dim ?? "law_texture_score";
    const selfScore = rec?.[dim] as number | undefined;

    const features: unknown[] = [];
    const labels: { mid: [number, number]; delta: number }[] = [];
    if (self) {
      for (const n of neighbors) {
        const c = centroids.get(n.county_fips);
        if (!c) continue;
        features.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [self, c] } });
        const ns = n[dim as keyof typeof n] as number | undefined;
        if (typeof selfScore === "number" && typeof ns === "number") {
          labels.push({ mid: [(self[0] + c[0]) / 2, (self[1] + c[1]) / 2], delta: selfScore - ns });
        }
      }
    }
    (map.getSource("border-links") as maplibregl.GeoJSONSource | undefined)?.setData({
      type: "FeatureCollection",
      features: features as never,
    });
    map.setFilter("county-neighbors", ["in", ["get", "county_fips"], ["literal", neighbors.map((n) => n.county_fips)]]);
    setLinks(labels);
    // gentle regional focus so the selected county + its cross-state links are legible
    if (self) map.easeTo({ center: self, zoom: Math.max(map.getZoom(), 4.8), duration: 650 });
  }, [selectedFips, layer, data, centroids]);

  // ---- hover outline ----
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current || !map.getLayer("county-hover")) return;
    map.setFilter("county-hover", ["==", ["get", "county_fips"], hover?.fips ?? "__none__"]);
  }, [hover]);

  // ---- state-line seam network (shown when a Border layer is active) ----
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current || !map.getLayer("seams")) return;
    const border = BORDER_LAYERS[layer];
    if (!border) {
      map.setLayoutProperty("seams", "visibility", "none");
      return;
    }
    const dim = border.dim;
    const seen = new Set<string>();
    const feats: unknown[] = [];
    for (const r of data.metrics) {
      const sc = r[dim] as number | undefined;
      const c0 = centroids.get(r.county_fips);
      if (typeof sc !== "number" || !c0) continue;
      for (const n of r.cross_state_neighbors ?? []) {
        const ns = (n as unknown as Record<string, number>)[dim];
        const c1 = centroids.get(n.county_fips);
        if (typeof ns !== "number" || !c1) continue;
        const key = [r.county_fips, n.county_fips].sort().join("|");
        if (seen.has(key)) continue;
        seen.add(key);
        const delta = sc - ns;
        feats.push({
          type: "Feature",
          properties: {
            color: colorForValue(data.metrics, layer, delta),
            width: 1.3 + Math.min(4.5, Math.abs(delta) / 7),
          },
          geometry: { type: "LineString", coordinates: [c0, c1] },
        });
      }
    }
    (map.getSource("seams") as maplibregl.GeoJSONSource | undefined)?.setData({
      type: "FeatureCollection",
      features: feats as never,
    });
    map.setLayoutProperty("seams", "visibility", "visible");
  }, [layer, data, centroids]);

  const hoveredRec = hover ? data.metricsByFips.get(hover.fips) : null;
  const tt = hover && hoveredRec;
  const isCat = scaleFor(layer) === "categorical";

  return (
    <div
      style={{
        flex: 1,
        minHeight: 0,
        display: "flex",
        flexDirection: "column",
        background: "radial-gradient(circle at 50% 45%, #f2f4f8 0%, #e4e7ef 100%)",
        overflow: "hidden",
      }}
    >
      {/* legend title */}
      <div style={{ flex: "none", padding: "13px 18px 6px" }}>
        <div style={{ fontFamily: FONT.display, fontSize: 17, fontWeight: 600, color: C.navy }}>
          {metricLabel(data.meta, layer)}
        </div>
        <div style={{ fontFamily: FONT.sans, fontSize: 12, color: C.slate, marginTop: 2 }}>
          {metricSub(data.meta, layer)}
        </div>
      </div>

      {/* map */}
      <div style={{ flex: 1, minHeight: 0, position: "relative" }}>
        <div ref={containerRef} style={{ position: "absolute", inset: 0 }} />

        {/* cross-state connector delta labels (projected to screen, follow pan/zoom) */}
        {mapRef.current &&
          links.map((l, i) => {
            const p = mapRef.current!.project(l.mid);
            return (
              <div
                key={i}
                style={{
                  position: "absolute",
                  left: p.x,
                  top: p.y,
                  transform: "translate(-50%,-50%)",
                  zIndex: 6,
                  pointerEvents: "none",
                  background: "#c8851b",
                  color: "#fff",
                  fontFamily: FONT.mono,
                  fontSize: 10,
                  fontWeight: 600,
                  padding: "1px 5px",
                  borderRadius: 5,
                  boxShadow: "0 1px 4px rgba(28,31,58,.3)",
                }}
              >
                {l.delta > 0 ? "+" : ""}
                {Math.round(l.delta)}
              </div>
            );
          })}

        {/* cursor tooltip */}
        {tt && (
          <div
            style={{
              position: "absolute",
              left: Math.min(hover!.x + 14, (containerRef.current?.clientWidth ?? 9999) - 214),
              top: Math.max(hover!.y - 10, 6),
              zIndex: 50,
              pointerEvents: "none",
              background: C.navy,
              color: "#fff",
              borderRadius: 8,
              padding: "10px 12px",
              width: 200,
              boxShadow: "0 8px 24px rgba(28,31,58,.28)",
            }}
          >
            <div style={{ fontFamily: FONT.display, fontSize: 13, fontWeight: 600 }}>{hoveredRec!.county_name}</div>
            <div style={{ fontFamily: FONT.mono, fontSize: 10, color: C.navyMuted, marginTop: 1 }}>
              {hoveredRec!.state} · {hoveredRec!.county_fips}
            </div>
            <Row label={metricLabel(data.meta, layer)} valueColor={colorForValue(data.metrics, layer, hoveredRec![layer] as number)}>
              {formatMetric(layer, hoveredRec![layer] as number | string | null)}
            </Row>
            <Row label="Trend" muted>
              {POLITICAL_LABELS[hoveredRec!.political_shift_label] ?? hoveredRec!.political_shift_label}
            </Row>
            <Row label="Top theme" muted>
              {topTheme(data.meta, hoveredRec!)?.label ?? "—"}
            </Row>
            <Row label="Law chunks" muted>
              {hoveredRec!.law_count}
            </Row>
          </div>
        )}

        {/* legend */}
        <div
          style={{
            position: "absolute",
            bottom: 14,
            left: 16,
            zIndex: 5,
            background: "rgba(255,255,255,.82)",
            backdropFilter: "blur(4px)",
            borderRadius: 9,
            padding: "10px 12px",
            border: `1px solid ${C.line}`,
          }}
        >
          {isCat ? (
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "3px 12px" }}>
              {Object.entries(POLITICAL_COLORS).map(([k, color]) => (
                <div key={k} style={{ display: "flex", alignItems: "center", gap: 5 }}>
                  <span style={{ width: 9, height: 9, borderRadius: 2, background: color }} />
                  <span style={{ fontFamily: FONT.mono, fontSize: 9, color: C.slate }}>{POLITICAL_LABELS[k]}</span>
                </div>
              ))}
            </div>
          ) : (
            <>
              <div style={{ width: 170, height: 9, borderRadius: 5, background: legendGradient(layer) }} />
              <div style={{ display: "flex", justifyContent: "space-between", marginTop: 6 }}>
                <LegendEnd>{formatMetric(layer, legendBounds(data, layer)[0])}</LegendEnd>
                <LegendEnd>{formatMetric(layer, legendBounds(data, layer)[1])}</LegendEnd>
              </div>
            </>
          )}
        </div>

        <div
          style={{
            position: "absolute",
            bottom: 14,
            right: 16,
            zIndex: 5,
            background: "rgba(255,255,255,.82)",
            backdropFilter: "blur(4px)",
            border: `1px solid ${C.line}`,
            borderRadius: 8,
            padding: "6px 9px",
            fontFamily: FONT.mono,
            fontSize: 10,
            color: "#7c819c",
            textAlign: "right",
            lineHeight: 1.4,
          }}
        >
          {data.meta.counts.counties_with_data} counties with sampled law data
          <br />
          {data.metrics.length ? "click a county · geometry: US Census" : ""}
        </div>
      </div>
    </div>
  );
}

function legendBounds(data: AppData, layer: string): [number, number] {
  // Use trimmed domain (same as the choropleth ramp) so legend ends match the colors.
  const [lo, hi] = domainFor(data.metrics, layer);
  if (scaleFor(layer) === "div" || scaleFor(layer) === "shift") {
    const m = Math.max(Math.abs(lo), Math.abs(hi));
    return [-m, m];
  }
  return [lo, hi];
}

function Row({
  label,
  children,
  valueColor,
  muted,
}: {
  label: string;
  children: React.ReactNode;
  valueColor?: string;
  muted?: boolean;
}) {
  return (
    <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginTop: muted ? 3 : 8 }}>
      <span style={{ fontFamily: FONT.sans, fontSize: 11, color: muted ? C.navyMuted : "#b8bce0" }}>{label}</span>
      <span
        style={{
          fontFamily: muted ? FONT.sans : FONT.display,
          fontSize: muted ? 11 : 14,
          fontWeight: muted ? 400 : 600,
          color: valueColor ?? "#dfe2f4",
        }}
      >
        {children}
      </span>
    </div>
  );
}

function LegendEnd({ children }: { children: React.ReactNode }) {
  return <span style={{ fontFamily: FONT.mono, fontSize: 10, color: C.slate }}>{children}</span>;
}
