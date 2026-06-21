"use client";

import { useMemo, useState } from "react";
import type { AppData } from "@/lib/data";
import { colorForValue } from "@/lib/metrics";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

const DIMS = [
  { key: "law", score: "law_texture_score", gap: "border_texture_gap", mm: "mismatch_score", label: "Law" },
  { key: "housing", score: "housing_texture_score", gap: "housing_border_gap", mm: "housing_mismatch", label: "Housing" },
  { key: "enforcement", score: "enforcement_texture_score", gap: "enforcement_border_gap", mm: "enforcement_mismatch", label: "Enforcement" },
  { key: "morality", score: "morality_texture_score", gap: "morality_border_gap", mm: "morality_mismatch", label: "Morality" },
] as const;

interface Pair {
  aFips: string;
  a: string;
  aState: string;
  bState: string;
  b: string;
  delta: number;
  stateEffect: number;
  demoPred: number;
}

const num = (v: unknown): number | null => (typeof v === "number" ? v : null);

export default function BorderSeams({ data }: { data: AppData }) {
  const [dim, setDim] = useState<(typeof DIMS)[number]>(DIMS[0]);
  const [view, setView] = useState<"counties" | "states">("counties");
  const [sort, setSort] = useState<"jump" | "purest">("jump");
  const setSelected = useStore((s) => s.setSelected);
  const setLayer = useStore((s) => s.setLayer);

  const pairs = useMemo<Pair[]>(() => {
    const seen = new Set<string>();
    const out: Pair[] = [];
    for (const r of data.metrics) {
      const aScore = num(r[dim.score]);
      const aMm = num(r[dim.mm]);
      if (aScore === null) continue;
      for (const n of r.cross_state_neighbors ?? []) {
        const key = [r.county_fips, n.county_fips].sort().join("|");
        if (seen.has(key)) continue;
        const b = data.metricsByFips.get(n.county_fips);
        const bScore = num(b?.[dim.score]);
        const bMm = num(b?.[dim.mm]);
        if (bScore === null) continue;
        seen.add(key);
        const delta = aScore - bScore;
        const stateEffect = aMm !== null && bMm !== null ? aMm - bMm : delta;
        out.push({
          aFips: r.county_fips,
          a: `${r.county_name}, ${r.state}`,
          aState: r.state,
          bState: n.state,
          b: `${n.county_name}, ${n.state}`,
          delta,
          stateEffect,
          demoPred: delta - stateEffect,
        });
      }
    }
    // "Purest" = big state effect, small demographic explanation.
    const score = (p: Pair) => (sort === "jump" ? Math.abs(p.delta) : Math.abs(p.stateEffect) - 0.6 * Math.abs(p.demoPred));
    return out.sort((x, y) => score(y) - score(x));
  }, [data, dim, sort]);

  const statePairs = useMemo(() => {
    const agg = new Map<string, { a: string; b: string; sum: number; sumState: number; n: number }>();
    for (const p of pairs) {
      const [a, b] = [p.aState, p.bState].sort();
      const key = `${a}|${b}`;
      const g = agg.get(key) ?? { a, b, sum: 0, sumState: 0, n: 0 };
      g.sum += Math.abs(p.delta);
      g.sumState += Math.abs(p.stateEffect);
      g.n += 1;
      agg.set(key, g);
    }
    return [...agg.values()]
      .map((g) => ({ ...g, avg: g.sum / g.n, avgState: g.sumState / g.n }))
      .sort((x, y) => y.avg - x.avg)
      .slice(0, 40);
  }, [pairs]);

  return (
    <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", padding: "10px 16px" }}>
      <div style={{ flex: "none", display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        {DIMS.map((d) => (
          <Chip key={d.key} active={d.key === dim.key} onClick={() => setDim(d)}>
            {d.label}
          </Chip>
        ))}
        <span style={{ width: 1, height: 16, background: C.line, margin: "0 2px" }} />
        <Chip active={view === "counties"} onClick={() => setView("counties")}>County seams</Chip>
        <Chip active={view === "states"} onClick={() => setView("states")}>State lines</Chip>
        {view === "counties" && (
          <>
            <span style={{ width: 1, height: 16, background: C.line, margin: "0 2px" }} />
            <Chip active={sort === "jump"} onClick={() => setSort("jump")}>By jump</Chip>
            <Chip active={sort === "purest"} onClick={() => setSort("purest")}>Purest</Chip>
          </>
        )}
        <span style={{ marginLeft: "auto", fontFamily: FONT.mono, fontSize: 11, color: C.muted }}>
          {view === "counties" ? `${pairs.length} seams` : `${statePairs.length} state lines`}
        </span>
      </div>

      {view === "counties" ? (
        <div className="scroll-thin" style={gridStyle}>
          {pairs.slice(0, 80).map((p) => (
            <button key={p.aFips + p.b} onClick={() => { setLayer(dim.gap); setSelected(p.aFips); }} style={rowBtn}>
              <span style={{ fontFamily: FONT.mono, fontSize: 13, fontWeight: 600, color: colorForValue(data.metrics, dim.gap, p.delta), width: 32, textAlign: "right" }}>
                {p.delta > 0 ? "+" : ""}{Math.round(p.delta)}
              </span>
              <span style={{ flex: 1, minWidth: 0, fontFamily: FONT.sans, fontSize: 12, color: C.navy, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                {p.a} <span style={{ color: C.faint }}>vs</span> {p.b}
              </span>
              <span title="state-line effect" style={{ fontFamily: FONT.mono, fontSize: 10, color: C.magenta, width: 56, textAlign: "right" }}>
                state {p.stateEffect > 0 ? "+" : ""}{Math.round(p.stateEffect)}
              </span>
            </button>
          ))}
        </div>
      ) : (
        <div className="scroll-thin" style={gridStyle}>
          {statePairs.map((s) => (
            <div key={s.a + s.b} style={{ ...rowBtn, cursor: "default" }}>
              <span style={{ fontFamily: FONT.display, fontSize: 13, fontWeight: 700, color: C.navy, width: 70 }}>
                {s.a} ↔ {s.b}
              </span>
              <div style={{ flex: 1, height: 6, background: C.lineSoft, borderRadius: 3 }}>
                <div style={{ width: `${Math.min(100, s.avg * 2.2)}%`, height: "100%", background: C.purpleMid, borderRadius: 3 }} />
              </div>
              <span style={{ fontFamily: FONT.mono, fontSize: 11, fontWeight: 600, color: C.navy, width: 30, textAlign: "right" }}>
                {Math.round(s.avg)}
              </span>
              <span style={{ fontFamily: FONT.mono, fontSize: 9, color: C.muted, width: 40, textAlign: "right" }}>
                {s.n} seam{s.n === 1 ? "" : "s"}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

const gridStyle: React.CSSProperties = {
  flex: 1,
  minHeight: 0,
  overflowY: "auto",
  marginTop: 9,
  display: "grid",
  gridTemplateColumns: "repeat(2,1fr)",
  gap: "4px 16px",
  alignContent: "start",
};

const rowBtn: React.CSSProperties = {
  display: "flex",
  alignItems: "center",
  gap: 9,
  border: "none",
  borderBottom: `1px solid ${C.lineSoft}`,
  background: "transparent",
  cursor: "pointer",
  padding: "5px 2px",
  textAlign: "left",
};

function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      onClick={onClick}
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
      {children}
    </button>
  );
}
