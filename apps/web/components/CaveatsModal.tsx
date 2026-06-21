"use client";

import type { AppData } from "@/lib/data";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

interface Source {
  what: string;
  name: string;
  url: string;
  note?: string;
  credit?: { label: string; url: string }[];
}

const SOURCES: Source[] = [
  {
    what: "Local law text & LOCUS scores",
    name: "LOCUS-v1 (HuggingFace)",
    url: "https://huggingface.co/datasets/LocalLaws/LOCUS-v1",
    credit: [
      { label: "Joseph Barrow", url: "https://x.com/barrowjoseph/status/2067993371541492025" },
      { label: "Denis Peskoff", url: "https://x.com/DenisPeskoff" },
    ],
  },
  { what: "County & state geometry", name: "us-atlas / U.S. Census", url: "https://github.com/topojson/us-atlas" },
  { what: "City → county crosswalk", name: "kelvins/US-Cities-Database", url: "https://github.com/kelvins/US-Cities-Database" },
  { what: "Demographics (ACS 5-year)", name: "CensusReporter · U.S. Census Bureau", url: "https://censusreporter.org" },
  {
    what: "Elections 2008–2024",
    name: "tonmcg/US_County_Level_Election_Results",
    url: "https://github.com/tonmcg/US_County_Level_Election_Results_08-24",
  },
];

const linkStyle: React.CSSProperties = { color: C.blue, textDecoration: "underline" };

export default function CaveatsModal({ data }: { data: AppData }) {
  const show = useStore((s) => s.showCaveats);
  const setShow = useStore((s) => s.setShowCaveats);
  if (!show) return null;

  const m = data.meta;
  const lawR2 = m.mismatch_model?.targets?.law_texture_score?.r2_cv5;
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
          <p style={{ margin: "18px 0 0", fontWeight: 600, color: C.navy }}>Sources &amp; credits</p>
          <ul style={{ margin: "8px 0 0", paddingLeft: 18 }}>
            {SOURCES.map((s) => (
              <li key={s.name} style={{ marginBottom: 5 }}>
                <strong>{s.what}</strong> —{" "}
                <a href={s.url} target="_blank" rel="noopener noreferrer" style={linkStyle}>
                  {s.name}
                </a>
                {s.credit && (
                  <>
                    {" "}by{" "}
                    {s.credit.map((c, i) => (
                      <span key={c.label}>
                        {i > 0 ? " & " : ""}
                        <a href={c.url} target="_blank" rel="noopener noreferrer" style={linkStyle}>
                          {c.label}
                        </a>
                      </span>
                    ))}
                  </>
                )}
                {s.note ? <span style={{ color: C.muted }}> ({s.note})</span> : null}
              </li>
            ))}
          </ul>
          <p style={{ margin: "8px 0 0", fontSize: 12, color: C.inkSoft }}>
            Civic Texture is an independent exploration; it is not affiliated with or endorsed by the dataset
            authors. All datasets belong to their respective creators. Source code:{" "}
            <a href="https://github.com/vu1n/civic-texture" target="_blank" rel="noopener noreferrer" style={linkStyle}>
              github.com/vu1n/civic-texture
            </a>
            .
          </p>
          <p style={{ margin: "10px 0 0" }}>
            Themes are keyword/regex weak labels; texture scores are percentile composites; the{" "}
            <strong>Mismatch</strong> is a per-dimension ridge-OLS residual (actual − model-predicted texture) on
            exogenous demographic, geographic, and political features (no law-side inputs). Cross-state border
            gaps are decomposed into demographic-predicted vs. state-line effect.
          </p>
          <p style={{ margin: "16px 0 0", fontFamily: FONT.mono, fontSize: 11, color: "#9298b4" }}>
            Build: {m.generated_with} · {m.counts.counties_with_data.toLocaleString()} counties · {m.counts.law_chunks_sampled.toLocaleString()} law chunks ·
            {" "}demographics &amp; elections {m.mock.demographics ? "synthetic" : "real"}
            {lawR2 != null ? ` · law mismatch CV R² ${lawR2}` : ""}. Not legal advice.
          </p>
        </div>
      </div>
    </div>
  );
}
