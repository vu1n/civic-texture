"use client";

import { useMemo } from "react";
import type { AppData } from "@/lib/data";
import { colorForValue, domainFor, formatMetric, metricLabel } from "@/lib/metrics";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

const PRESETS: [string, string, string][] = [
  ["median_home_value", "housing_texture_score", "Home value × Housing texture"],
  ["dem_margin_change_2012_2024", "morality_texture_score", "Political shift × Morality"],
  ["renter_share", "rule_without_voice_score", "Renters × Rule Without Voice"],
  ["college_attainment_rate", "law_texture_score", "College × Law texture"],
  ["dem_margin_2024", "public_order_share", "Dem margin × Public order"],
];

function frac(data: AppData, key: string, v: number): number {
  const [lo, hi] = domainFor(data.metrics, key);
  return Math.max(0, Math.min(1, (v - lo) / (hi - lo || 1)));
}

export default function Scatter({ data }: { data: AppData }) {
  const scatterX = useStore((s) => s.scatterX);
  const scatterY = useStore((s) => s.scatterY);
  const setX = useStore((s) => s.setScatterX);
  const setY = useStore((s) => s.setScatterY);
  const selectedFips = useStore((s) => s.selectedFips);
  const setSelected = useStore((s) => s.setSelected);

  const axes = data.meta.scatter_axes;

  const points = useMemo(() => {
    return data.metrics
      .filter((c) => typeof c[scatterX] === "number" && typeof c[scatterY] === "number")
      .map((c) => {
        const sel = c.county_fips === selectedFips;
        return {
          fips: c.county_fips,
          name: `${c.county_name}, ${c.state}`,
          left: (6 + frac(data, scatterX, c[scatterX] as number) * 88).toFixed(2),
          bottom: (6 + frac(data, scatterY, c[scatterY] as number) * 86).toFixed(2),
          color: colorForValue(data.metrics, "mismatch_score", c.mismatch_score),
          sel,
        };
      });
  }, [data, scatterX, scatterY, selectedFips]);

  const [xlo, xhi] = domainFor(data.metrics, scatterX);
  const [, yhi] = domainFor(data.metrics, scatterY);

  return (
    <div style={{ flex: 1, minHeight: 0, display: "flex", gap: 18, padding: "14px 16px" }}>
      <div style={{ flex: "none", width: 220, display: "flex", flexDirection: "column", gap: 11, overflowY: "auto" }}>
        <AxisSelect label="Y axis · vertical" value={scatterY} onChange={setY} axes={axes} />
        <AxisSelect label="X axis · horizontal" value={scatterX} onChange={setX} axes={axes} />
        <div style={{ fontFamily: FONT.mono, fontSize: 10, color: C.muted, textTransform: "uppercase", letterSpacing: "0.08em", marginTop: 2 }}>
          Presets
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
          {PRESETS.map(([x, y, label]) => {
            const active = scatterX === x && scatterY === y;
            return (
              <button
                key={label}
                onClick={() => {
                  setX(x);
                  setY(y);
                }}
                style={{
                  textAlign: "left",
                  border: `1px solid ${C.line}`,
                  background: active ? C.purpleSoft : "#fff",
                  cursor: "pointer",
                  padding: "6px 9px",
                  borderRadius: 6,
                  fontFamily: FONT.sans,
                  fontSize: 11,
                  color: active ? C.purple : C.inkSoft,
                }}
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>

      <div
        style={{
          flex: 1,
          minWidth: 0,
          position: "relative",
          borderLeft: `1.5px solid ${C.line3}`,
          borderBottom: `1.5px solid ${C.line3}`,
          margin: "6px 8px 22px 30px",
        }}
      >
        {points.map((p) => (
          <div
            key={p.fips}
            onClick={() => setSelected(p.fips)}
            title={p.name}
            style={{
              position: "absolute",
              width: p.sel ? 12 : 6,
              height: p.sel ? 12 : 6,
              borderRadius: "50%",
              left: `${p.left}%`,
              bottom: `${p.bottom}%`,
              transform: "translate(-50%,50%)",
              background: p.color,
              border: p.sel ? `2px solid ${C.navy}` : "1px solid rgba(255,255,255,.6)",
              opacity: p.sel ? 1 : 0.72,
              zIndex: p.sel ? 30 : 1,
              cursor: "pointer",
            }}
          />
        ))}
        <div style={{ position: "absolute", bottom: -20, left: "50%", transform: "translateX(-50%)", fontFamily: FONT.display, fontSize: 11, fontWeight: 600, color: "#5c6178", whiteSpace: "nowrap" }}>
          {metricLabel(data.meta, scatterX)} →
        </div>
        <div style={{ position: "absolute", left: -24, top: "50%", transform: "translateY(-50%) rotate(-90deg)", transformOrigin: "center", fontFamily: FONT.display, fontSize: 11, fontWeight: 600, color: "#5c6178", whiteSpace: "nowrap" }}>
          {metricLabel(data.meta, scatterY)} →
        </div>
        <div style={{ position: "absolute", bottom: -18, left: -26, fontFamily: FONT.mono, fontSize: 9, color: C.faint }}>
          {formatMetric(scatterX, xlo)}
        </div>
        <div style={{ position: "absolute", bottom: -18, right: 0, fontFamily: FONT.mono, fontSize: 9, color: C.faint }}>
          {formatMetric(scatterX, xhi)}
        </div>
        <div style={{ position: "absolute", top: -2, left: -26, fontFamily: FONT.mono, fontSize: 9, color: C.faint }}>
          {formatMetric(scatterY, yhi)}
        </div>
      </div>
    </div>
  );
}

function AxisSelect({
  label,
  value,
  onChange,
  axes,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  axes: { key: string; label: string }[];
}) {
  return (
    <div>
      <div style={{ fontFamily: FONT.mono, fontSize: 10, color: C.muted, textTransform: "uppercase", letterSpacing: "0.08em", marginBottom: 5 }}>
        {label}
      </div>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        style={{
          width: "100%",
          height: 32,
          background: "#f4f5f8",
          border: `1px solid ${C.line}`,
          borderRadius: 7,
          fontFamily: FONT.sans,
          fontSize: 12,
          color: C.navy,
          padding: "0 10px",
          cursor: "pointer",
        }}
      >
        {axes.map((a) => (
          <option key={a.key} value={a.key}>
            {a.label}
          </option>
        ))}
      </select>
    </div>
  );
}
