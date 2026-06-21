// Design color constants (from the approved Explorer design). Used for inline styles in the
// ported components so the look matches pixel-for-pixel.

export const C = {
  canvas: "#eef0f4",
  canvas2: "#e4e7ef",
  surface: "#ffffff",
  navy: "#1c1f3a",
  navy2: "#2a2e4d",
  navyBorder: "#3a3f63",
  magenta: "#cc2f63",
  magentaSoft: "#fbeef3",
  purple: "#4a3b8f",
  purpleSoft: "#ece9f7",
  purpleMid: "#8d7ad0",
  inkSoft: "#5c6178",
  slate: "#6c7290",
  muted: "#8b90a8",
  muted2: "#9298b4",
  faint: "#a7abc0",
  line: "#dfe2ea",
  lineSoft: "#eceef3",
  line2: "#e7e9f1",
  line3: "#d7dbe6",
  navyText: "#cdd1e8",
  navyMuted: "#9aa0c8",
  blue: "#2f5d99",
  red: "#b23b2e",
  teal: "#2f8f7a",
} as const;

export const FONT = {
  display: "var(--font-display), system-ui, sans-serif",
  sans: "var(--font-sans), system-ui, sans-serif",
  mono: "var(--font-mono), ui-monospace, monospace",
} as const;
