"use client";

import type { AppData } from "@/lib/data";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";
import Scatter from "./Scatter";
import LawSearch from "./LawSearch";
import BorderSeams from "./BorderSeams";

export default function Drawer({ data }: { data: AppData }) {
  const tab = useStore((s) => s.bottomTab);
  const setTab = useStore((s) => s.setBottomTab);

  return (
    <div
      style={{
        flex: "none",
        height: 268,
        background: C.surface,
        borderTop: `1px solid ${C.line}`,
        display: "flex",
        flexDirection: "column",
      }}
    >
      <div
        style={{
          flex: "none",
          display: "flex",
          alignItems: "center",
          gap: 4,
          padding: "10px 16px 0",
          borderBottom: `1px solid ${C.lineSoft}`,
        }}
      >
        <Tab active={tab === "scatter"} onClick={() => setTab("scatter")}>
          Compare · Scatterplot
        </Tab>
        <Tab active={tab === "law"} onClick={() => setTab("law")}>
          Law Search
        </Tab>
        <Tab active={tab === "border"} onClick={() => setTab("border")}>
          Border Seams
        </Tab>
        <span style={{ marginLeft: "auto", fontFamily: FONT.mono, fontSize: 10, color: C.faint }}>
          click any point, cell, or seam to open a county
        </span>
      </div>

      {tab === "scatter" ? <Scatter data={data} /> : tab === "law" ? <LawSearch data={data} /> : <BorderSeams data={data} />}
    </div>
  );
}

function Tab({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      onClick={onClick}
      style={{
        border: "none",
        background: "transparent",
        cursor: "pointer",
        padding: "8px 14px",
        fontFamily: FONT.display,
        fontSize: 13,
        fontWeight: 600,
        color: active ? C.navy : C.muted2,
        borderBottom: `2px solid ${active ? C.purple : "transparent"}`,
      }}
    >
      {children}
    </button>
  );
}
