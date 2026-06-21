"use client";

import { useMemo, useState } from "react";
import type { AppData } from "@/lib/data";
import type { CountyMetric } from "@/lib/types";
import { colorForValue } from "@/lib/metrics";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

const DIMS: { key: string; score: string; gap: string; label: string }[] = [
  { key: "law", score: "law_texture_score", gap: "border_texture_gap", label: "Law" },
  { key: "housing", score: "housing_texture_score", gap: "housing_border_gap", label: "Housing" },
  { key: "enforcement", score: "enforcement_texture_score", gap: "enforcement_border_gap", label: "Enforcement" },
  { key: "morality", score: "morality_texture_score", gap: "morality_border_gap", label: "Morality" },
];

interface Pair {
  aFips: string;
  a: string;
  aScore: number;
  b: string;
  bScore: number;
  delta: number;
}

export default function BorderSeams({ data }: { data: AppData }) {
  const [dim, setDim] = useState(DIMS[0]);
  const setSelected = useStore((s) => s.setSelected);
  const setLayer = useStore((s) => s.setLayer);

  const pairs = useMemo<Pair[]>(() => {
    const seen = new Set<string>();
    const out: Pair[] = [];
    for (const r of data.metrics) {
      const aScore = r[dim.score];
      const neighbors = (r.cross_state_neighbors ?? []) as Array<CountyMetric & { county_fips: string }>;
      if (typeof aScore !== "number" || !neighbors.length) continue;
      for (const n of neighbors) {
        const bScore = n[dim.score];
        if (typeof bScore !== "number") continue;
        const key = [r.county_fips, n.county_fips].sort().join("|");
        if (seen.has(key)) continue;
        seen.add(key);
        out.push({
          aFips: r.county_fips,
          a: `${r.county_name}, ${r.state}`,
          aScore,
          b: `${n.county_name}, ${n.state}`,
          bScore,
          delta: aScore - bScore,
        });
      }
    }
    return out.sort((x, y) => Math.abs(y.delta) - Math.abs(x.delta)).slice(0, 60);
  }, [data.metrics, dim]);

  const open = (p: Pair) => {
    setLayer(dim.gap);
    setSelected(p.aFips);
  };

  return (
    <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", padding: "12px 16px" }}>
      <div style={{ flex: "none", display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        <span style={{ fontFamily: FONT.sans, fontSize: 12, color: C.inkSoft }}>
          Adjacent counties across a state line, ranked by texture jump:
        </span>
        <div style={{ display: "flex", gap: 5 }}>
          {DIMS.map((d) => {
            const active = d.key === dim.key;
            return (
              <button
                key={d.key}
                onClick={() => setDim(d)}
                style={{
                  border: `1px solid ${active ? C.purple : C.line}`,
                  background: active ? C.purple : "#fff",
                  color: active ? "#fff" : C.inkSoft,
                  cursor: "pointer",
                  padding: "3px 10px",
                  borderRadius: 20,
                  fontFamily: FONT.sans,
                  fontSize: 11,
                  fontWeight: 500,
                }}
              >
                {d.label}
              </button>
            );
          })}
        </div>
        <span style={{ marginLeft: "auto", fontFamily: FONT.mono, fontSize: 11, color: C.muted }}>
          {pairs.length} seams
        </span>
      </div>

      <div
        className="scroll-thin"
        style={{ flex: 1, minHeight: 0, overflowY: "auto", marginTop: 10, display: "grid", gridTemplateColumns: "repeat(2,1fr)", gap: "6px 16px", alignContent: "start" }}
      >
        {pairs.map((p) => (
          <button
            key={p.aFips + p.b}
            onClick={() => open(p)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              border: "none",
              borderBottom: `1px solid ${C.lineSoft}`,
              background: "transparent",
              cursor: "pointer",
              padding: "6px 2px",
              textAlign: "left",
            }}
          >
            <span style={{ fontFamily: FONT.mono, fontSize: 13, fontWeight: 600, color: colorForValue(data.metrics, dim.gap, p.delta), width: 34, textAlign: "right" }}>
              {p.delta > 0 ? "+" : ""}
              {Math.round(p.delta)}
            </span>
            <span style={{ flex: 1, minWidth: 0, fontFamily: FONT.sans, fontSize: 12, color: C.navy, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
              {p.a} <span style={{ color: C.faint }}>vs</span> {p.b}
            </span>
            <span style={{ fontFamily: FONT.mono, fontSize: 10, color: C.muted }}>
              {Math.round(p.aScore)}/{Math.round(p.bScore)}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
