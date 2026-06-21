// Explorer UI state (Zustand) + lightweight URL sync for shareable links.

import { create } from "zustand";

export type BottomTab = "scatter" | "law" | "border";

export interface ExplorerState {
  layer: string;
  selectedFips: string | null;
  hoveredFips: string | null;
  bottomTab: BottomTab;
  scatterX: string;
  scatterY: string;
  lawQuery: string;
  lawTheme: string;
  countyQuery: string;
  showCaveats: boolean;

  setLayer: (k: string) => void;
  setSelected: (f: string | null) => void;
  setHovered: (f: string | null) => void;
  setBottomTab: (t: BottomTab) => void;
  setScatterX: (k: string) => void;
  setScatterY: (k: string) => void;
  setLawQuery: (q: string) => void;
  setLawTheme: (t: string) => void;
  setCountyQuery: (q: string) => void;
  setShowCaveats: (v: boolean) => void;
  hydrateFromUrl: () => void;
}

const DEFAULTS = {
  layer: "mismatch_score",
  scatterX: "median_home_value",
  scatterY: "housing_texture_score",
  bottomTab: "scatter" as BottomTab,
};

function pushUrl(partial: Record<string, string | null>) {
  if (typeof window === "undefined") return;
  const url = new URL(window.location.href);
  for (const [k, v] of Object.entries(partial)) {
    if (v === null || v === "") url.searchParams.delete(k);
    else url.searchParams.set(k, v);
  }
  window.history.replaceState(null, "", url);
}

export const useStore = create<ExplorerState>((set) => ({
  layer: DEFAULTS.layer,
  selectedFips: null,
  hoveredFips: null,
  bottomTab: DEFAULTS.bottomTab,
  scatterX: DEFAULTS.scatterX,
  scatterY: DEFAULTS.scatterY,
  lawQuery: "",
  lawTheme: "all",
  countyQuery: "",
  showCaveats: false,

  setLayer: (k) => {
    pushUrl({ layer: k });
    set({ layer: k });
  },
  setSelected: (f) => {
    pushUrl({ county: f });
    set({ selectedFips: f });
  },
  setHovered: (f) => set({ hoveredFips: f }),
  setBottomTab: (t) => set({ bottomTab: t }),
  setScatterX: (k) => {
    pushUrl({ x: k });
    set({ scatterX: k });
  },
  setScatterY: (k) => {
    pushUrl({ y: k });
    set({ scatterY: k });
  },
  setLawQuery: (q) => set({ lawQuery: q }),
  setLawTheme: (t) => set({ lawTheme: t }),
  setCountyQuery: (q) => set({ countyQuery: q }),
  setShowCaveats: (v) => set({ showCaveats: v }),

  hydrateFromUrl: () => {
    if (typeof window === "undefined") return;
    const p = new URL(window.location.href).searchParams;
    const next: Partial<ExplorerState> = {};
    if (p.get("layer")) next.layer = p.get("layer")!;
    if (p.get("county")) next.selectedFips = p.get("county")!;
    if (p.get("x")) next.scatterX = p.get("x")!;
    if (p.get("y")) next.scatterY = p.get("y")!;
    if (Object.keys(next).length) set(next);
  },
}));
