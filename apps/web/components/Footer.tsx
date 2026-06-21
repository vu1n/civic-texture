"use client";

import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

export default function Footer() {
  const setShowCaveats = useStore((s) => s.setShowCaveats);
  return (
    <footer
      style={{
        flex: "none",
        height: 30,
        background: C.canvas2,
        borderTop: `1px solid ${C.line3}`,
        display: "flex",
        alignItems: "center",
        padding: "0 18px",
      }}
    >
      <span style={{ fontFamily: FONT.sans, fontSize: 11, color: C.slate }}>
        Civic Texture analyzes public legal text and public data. Classifier results are probabilistic — a law in local code may be
        obsolete, preempted, or inapplicable. Not legal advice.
      </span>
      <a
        href="https://github.com/vu1n/civic-texture"
        target="_blank"
        rel="noopener noreferrer"
        style={{ marginLeft: "auto", fontFamily: FONT.display, fontSize: 11, fontWeight: 600, color: C.slate, textDecoration: "none" }}
      >
        GitHub ↗
      </a>
      <button
        onClick={() => setShowCaveats(true)}
        style={{ marginLeft: 16, background: "transparent", border: "none", cursor: "pointer", fontFamily: FONT.display, fontSize: 11, fontWeight: 600, color: C.purple }}
      >
        Read full caveats →
      </button>
    </footer>
  );
}
