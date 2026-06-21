"use client";

import { useMemo } from "react";
import type { AppData } from "@/lib/data";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

export default function LawSearch({ data }: { data: AppData }) {
  const query = useStore((s) => s.lawQuery);
  const setQuery = useStore((s) => s.setLawQuery);
  const theme = useStore((s) => s.lawTheme);
  const setTheme = useStore((s) => s.setLawTheme);
  const setSelected = useStore((s) => s.setSelected);

  const themeLabels = useMemo(() => {
    const m: Record<string, string> = {};
    for (const t of data.meta.themes) m[t.key] = t.label;
    return m;
  }, [data.meta.themes]);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    let cards = data.cards;
    if (theme !== "all") cards = cards.filter((c) => c.themes.includes(theme));
    if (q) {
      cards = cards.filter(
        (c) =>
          c.excerpt.toLowerCase().includes(q) ||
          c.matched_terms.join(" ").toLowerCase().includes(q) ||
          c.county.toLowerCase().includes(q) ||
          c.header.toLowerCase().includes(q) ||
          c.themes.some((t) => (themeLabels[t] ?? t).toLowerCase().includes(q)) ||
          c.state.toLowerCase() === q,
      );
    }
    return cards;
  }, [data.cards, query, theme, themeLabels]);

  const chips = [{ key: "all", label: "All" }, ...data.meta.themes.map((t) => ({ key: t.key, label: t.label }))];

  return (
    <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", padding: "12px 16px" }}>
      <div style={{ flex: "none", display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
        <div style={{ position: "relative", width: 300 }}>
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search law text: ADU, curfew, good moral character…"
            style={{
              width: "100%",
              height: 32,
              background: "#f4f5f8",
              border: `1px solid ${C.line}`,
              borderRadius: 7,
              fontFamily: FONT.sans,
              fontSize: 12,
              color: C.navy,
              padding: "0 10px 0 30px",
              outline: "none",
            }}
          />
          <span style={{ position: "absolute", left: 10, top: "50%", transform: "translateY(-50%)", color: "#9298b4", fontFamily: FONT.mono, fontSize: 12 }}>
            ⌕
          </span>
        </div>
        <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
          {chips.map((chip) => {
            const active = theme === chip.key;
            return (
              <button
                key={chip.key}
                onClick={() => setTheme(chip.key)}
                style={{
                  border: `1px solid ${active ? C.purple : C.line}`,
                  background: active ? C.purple : "#fff",
                  color: active ? "#fff" : C.inkSoft,
                  cursor: "pointer",
                  padding: "4px 10px",
                  borderRadius: 20,
                  fontFamily: FONT.sans,
                  fontSize: 11,
                  fontWeight: 500,
                }}
              >
                {chip.label}
              </button>
            );
          })}
        </div>
        <span style={{ marginLeft: "auto", fontFamily: FONT.mono, fontSize: 11, color: C.muted }}>
          {results.length} matches
        </span>
      </div>

      <div
        className="scroll-thin"
        style={{
          flex: 1,
          minHeight: 0,
          overflowY: "auto",
          marginTop: 10,
          display: "grid",
          gridTemplateColumns: "repeat(3, 1fr)",
          gap: 10,
          alignContent: "start",
        }}
      >
        {results.slice(0, 60).map((card) => {
          const primary = card.themes[0];
          return (
            <div
              key={card.law_id}
              onClick={() => setSelected(card.county_fips)}
              style={{ border: `1px solid ${C.line2}`, borderRadius: 9, padding: 12, cursor: "pointer", background: "#fafbfd" }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 7, marginBottom: 7 }}>
                <span style={{ fontFamily: FONT.display, fontSize: 10, fontWeight: 600, color: C.purple, background: C.purpleSoft, padding: "2px 8px", borderRadius: 20 }}>
                  {themeLabels[primary] ?? primary}
                </span>
                <span style={{ fontFamily: FONT.mono, fontSize: 10, color: "#9298b4" }}>{card.confidence.toFixed(2)}</span>
              </div>
              <div style={{ fontFamily: FONT.sans, fontSize: 12, lineHeight: 1.5, color: "#3c4054" }}>{card.excerpt}</div>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginTop: 9, paddingTop: 8, borderTop: `1px solid ${C.lineSoft}` }}>
                <span style={{ fontFamily: FONT.mono, fontSize: 10, color: C.muted }}>
                  {card.county}, {card.state}
                </span>
                <span style={{ fontFamily: FONT.sans, fontSize: 10, color: C.faint }}>{card.matched_terms.slice(0, 2).join(", ")}</span>
              </div>
            </div>
          );
        })}
        {results.length === 0 && (
          <div style={{ gridColumn: "1 / -1", fontFamily: FONT.sans, fontSize: 13, color: C.muted, padding: "18px 4px" }}>
            No matches. Try a theme chip, a keyword like <em>ADU</em> or <em>curfew</em>, or a county name.
          </div>
        )}
      </div>
    </div>
  );
}
