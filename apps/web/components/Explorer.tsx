"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import type { AppData } from "@/lib/data";
import { defaultFips, loadAll } from "@/lib/data";
import { clearDomainCache } from "@/lib/metrics";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";
import Header from "./Header";
import Drawer from "./Drawer";
import CountyPanel from "./CountyPanel";
import Footer from "./Footer";
import CaveatsModal from "./CaveatsModal";

// MapLibre touches `window`, so it must be client-only.
const MapView = dynamic(() => import("./MapView"), {
  ssr: false,
  loading: () => <div style={{ flex: 1, minHeight: 0, background: C.canvas2 }} />,
});

export default function Explorer() {
  const [data, setData] = useState<AppData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const selectedFips = useStore((s) => s.selectedFips);
  const setSelected = useStore((s) => s.setSelected);
  const hydrateFromUrl = useStore((s) => s.hydrateFromUrl);

  useEffect(() => {
    hydrateFromUrl();
    loadAll()
      .then((d) => {
        clearDomainCache();
        setData(d);
        // Set a default county if URL didn't pick one (or picked a missing one).
        const cur = useStore.getState().selectedFips;
        if (!cur || !d.metricsByFips.has(cur)) setSelected(defaultFips(d.metrics));
      })
      .catch((e) => setError(String(e?.message ?? e)));
  }, [hydrateFromUrl, setSelected]);

  if (error) {
    return (
      <Centered>
        <div style={{ fontFamily: FONT.display, fontSize: 18, fontWeight: 600, color: C.magenta }}>
          Couldn’t load data
        </div>
        <div style={{ fontFamily: FONT.mono, fontSize: 12, color: C.muted, marginTop: 8 }}>{error}</div>
        <div style={{ fontFamily: FONT.sans, fontSize: 13, color: C.inkSoft, marginTop: 14, maxWidth: 420, textAlign: "center" }}>
          Build the data first: <code>cd pipelines &amp;&amp; uv run python scripts/build_sample.py</code>
        </div>
      </Centered>
    );
  }

  if (!data) {
    return (
      <Centered>
        <span style={{ width: 11, height: 11, borderRadius: "50%", background: C.magenta, display: "inline-block" }} />
        <div style={{ fontFamily: FONT.display, fontSize: 17, fontWeight: 600, marginTop: 12 }}>Civic Texture</div>
        <div style={{ fontFamily: FONT.mono, fontSize: 11, color: C.muted, marginTop: 6 }}>loading the grain of local law…</div>
      </Centered>
    );
  }

  return (
    <div
      style={{
        height: "100vh",
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
        background: C.canvas,
        color: C.navy,
        fontFamily: FONT.sans,
      }}
    >
      <Header data={data} />
      <div style={{ flex: 1, minHeight: 0, display: "flex" }}>
        <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column" }}>
          <MapView data={data} />
          <Drawer data={data} />
        </div>
        <CountyPanel data={data} key={selectedFips ?? "none"} />
      </div>
      <Footer />
      <CaveatsModal data={data} />
    </div>
  );
}

function Centered({ children }: { children: React.ReactNode }) {
  return (
    <div
      style={{
        height: "100vh",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        background: C.canvas,
      }}
    >
      {children}
    </div>
  );
}
