"use client";

import type { AppData } from "@/lib/data";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

export default function CaveatsModal({ data }: { data: AppData }) {
  const show = useStore((s) => s.showCaveats);
  const setShow = useStore((s) => s.setShowCaveats);
  if (!show) return null;

  const m = data.meta;
  return (
    <div
      onClick={() => setShow(false)}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 200,
        background: "rgba(28,31,58,.55)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 30,
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="ct-fade scroll-thin"
        style={{ background: "#fff", borderRadius: 14, maxWidth: 560, width: "100%", maxHeight: "84vh", overflowY: "auto", padding: "30px 32px" }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 6 }}>
          <div style={{ fontFamily: FONT.display, fontSize: 20, fontWeight: 700, color: C.navy }}>About Civic Texture &amp; Caveats</div>
          <button
            onClick={() => setShow(false)}
            style={{ background: "#f1f2f7", border: "none", borderRadius: 8, width: 30, height: 30, cursor: "pointer", fontSize: 15, color: C.inkSoft }}
          >
            ✕
          </button>
        </div>
        <div style={{ fontFamily: FONT.sans, fontSize: 13, lineHeight: 1.6, color: "#3c4054" }}>
          <p style={{ margin: "10px 0 0" }}>
            Civic Texture maps the <em>texture</em> of local government — how a place is actually governed through its ordinances — and
            compares it to who lives there, who votes there, and who holds power.
          </p>
          <p style={{ margin: "14px 0 0", fontWeight: 600, color: C.navy }}>Please read before drawing conclusions:</p>
          <ul style={{ margin: "8px 0 0", paddingLeft: 18 }}>
            {m.caveats.map((c) => (
              <li key={c} style={{ marginBottom: 6 }}>
                {c}
              </li>
            ))}
          </ul>
          <p style={{ margin: "16px 0 0", fontWeight: 600, color: C.navy }}>How themes are detected</p>
          <p style={{ margin: "6px 0 0" }}>
            Themes are transparent keyword/regex matches over local code text — weak labels, not enforceability findings. Detected themes:{" "}
            {m.themes.map((t) => t.label).join(", ")}.
          </p>
          <p style={{ margin: "16px 0 0", fontFamily: FONT.mono, fontSize: 11, color: "#9298b4" }}>
            Build: {m.generated_with} · {m.counts.counties_with_data} counties · {m.counts.law_chunks_sampled.toLocaleString()} law chunks ·
            {" "}demographics &amp; elections are {m.mock.demographics ? "synthetic placeholders" : "real"} in this build. Mismatch is the centerpiece metric.
          </p>
        </div>
      </div>
    </div>
  );
}
