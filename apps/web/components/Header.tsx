"use client";

import { useMemo, useState } from "react";
import type { AppData } from "@/lib/data";
import { layerOptions } from "@/lib/metrics";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

export default function Header({ data }: { data: AppData }) {
  const layer = useStore((s) => s.layer);
  const setLayer = useStore((s) => s.setLayer);
  const setSelected = useStore((s) => s.setSelected);
  const setShowCaveats = useStore((s) => s.setShowCaveats);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);

  const options = useMemo(() => layerOptions(data.meta), [data.meta]);

  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return [];
    return data.metrics
      .filter((m) => `${m.county_name} ${m.state}`.toLowerCase().includes(q))
      .sort((a, b) => b.law_count - a.law_count)
      .slice(0, 7);
  }, [query, data.metrics]);

  const choose = (fips: string) => {
    setSelected(fips);
    setQuery("");
    setOpen(false);
  };

  return (
    <header
      style={{
        flex: "none",
        height: 60,
        background: C.navy,
        display: "flex",
        alignItems: "center",
        gap: 20,
        padding: "0 22px",
        zIndex: 30,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
        <span style={{ width: 11, height: 11, borderRadius: "50%", background: C.magenta }} />
        <span style={{ fontFamily: FONT.display, fontSize: 18, fontWeight: 600, color: "#fff", letterSpacing: "-0.01em" }}>
          Civic Texture
        </span>
      </div>

      <div style={{ position: "relative", flex: 1, maxWidth: 320 }}>
        <input
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && matches[0]) choose(matches[0].county_fips);
            if (e.key === "Escape") setOpen(false);
          }}
          placeholder="Search a county…"
          style={{
            width: "100%",
            height: 34,
            background: C.navy2,
            border: `1px solid ${C.navyBorder}`,
            borderRadius: 7,
            color: "#fff",
            fontFamily: FONT.sans,
            fontSize: 13,
            padding: "0 12px 0 32px",
            outline: "none",
          }}
        />
        <span
          style={{
            position: "absolute",
            left: 11,
            top: "50%",
            transform: "translateY(-50%)",
            color: "#7a80a8",
            fontFamily: FONT.mono,
            fontSize: 13,
          }}
        >
          ⌕
        </span>
        {open && matches.length > 0 && (
          <div
            className="ct-fade"
            style={{
              position: "absolute",
              top: 40,
              left: 0,
              right: 0,
              background: C.surface,
              border: `1px solid ${C.line}`,
              borderRadius: 8,
              boxShadow: "0 8px 24px rgba(28,31,58,.18)",
              overflow: "hidden",
              zIndex: 50,
            }}
          >
            {matches.map((m) => (
              <button
                key={m.county_fips}
                onMouseDown={() => choose(m.county_fips)}
                style={{
                  display: "flex",
                  width: "100%",
                  alignItems: "baseline",
                  justifyContent: "space-between",
                  gap: 8,
                  border: "none",
                  background: "transparent",
                  cursor: "pointer",
                  padding: "8px 12px",
                  textAlign: "left",
                }}
              >
                <span style={{ fontFamily: FONT.sans, fontSize: 13, color: C.navy }}>
                  {m.county_name}, {m.state}
                </span>
                <span style={{ fontFamily: FONT.mono, fontSize: 10, color: C.muted }}>{m.law_count} laws</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: 8, marginLeft: "auto" }}>
        <span style={{ fontFamily: FONT.display, fontSize: 11, color: C.navyMuted, letterSpacing: "0.04em" }}>
          MAP LAYER
        </span>
        <div style={{ position: "relative" }}>
          <select
            value={layer}
            onChange={(e) => setLayer(e.target.value)}
            style={{
              height: 34,
              background: C.navy2,
              border: `1px solid ${C.navyBorder}`,
              borderRadius: 7,
              color: "#fff",
              fontFamily: FONT.sans,
              fontSize: 13,
              padding: "0 30px 0 12px",
              outline: "none",
              cursor: "pointer",
            }}
          >
            {options.map((o) => (
              <option key={o.key} value={o.key} style={{ color: "#000" }}>
                {o.label}
              </option>
            ))}
          </select>
          <span
            style={{
              position: "absolute",
              right: 11,
              top: "50%",
              transform: "translateY(-50%)",
              pointerEvents: "none",
              color: C.navyMuted,
              fontSize: 10,
            }}
          >
            ▼
          </span>
        </div>
      </div>

      <button
        onClick={() => setShowCaveats(true)}
        style={{
          height: 34,
          background: "transparent",
          border: `1px solid ${C.navyBorder}`,
          borderRadius: 7,
          color: C.navyText,
          fontFamily: FONT.sans,
          fontSize: 13,
          padding: "0 14px",
          cursor: "pointer",
        }}
      >
        About · Caveats
      </button>
    </header>
  );
}
