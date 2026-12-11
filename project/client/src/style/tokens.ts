// The one source of colours, fonts and sizes (core/view/style).
import { steps } from "./color";

export const colors = {
  background: "#FAF9F7",
  surface: "#FFFFFF",
  border: "#E6E2DC",
  muted: "#6B655C",
  text: "#24211D",
  accent: "#4A55A2",
  accentLight: "#E3E5F4",
  ok: "#2F7A4F",
  warning: "#A86B0C",
  error: "#A8322D",
  mapBoxBorder: "#CFCAC1",
} as const;

export const fonts = {
  sans: '"Inter", system-ui, sans-serif',
  mono: '"JetBrains Mono", ui-monospace, monospace',
} as const;

export const radius = "4px";

/** Map colours (rule 8). The time scale is core/view/time-scale (P5-05). */
export const map = {
  populationStops: ["#FBEEDD", "#F0A060", "#8A4A1C"],
  routes: { ambulance: "#4A55A2", fire: "#C4502A" },
  compareStops: ["#5E3C99", "#F2F2F2", "#E66101"], // faster → no change → slower
  timeScale: {
    under: ["#FCFDBF", "#FEA16E"],
    over: ["#969696", "#F2F2F2"],
    white: "#FFFFFF",
  },
} as const;

export const populationSteps = steps([...map.populationStops], 10);

const cssVars: Record<string, string> = {
  "--color-bg": colors.background,
  "--color-surface": colors.surface,
  "--color-border": colors.border,
  "--color-muted": colors.muted,
  "--color-text": colors.text,
  "--color-accent": colors.accent,
  "--color-accent-light": colors.accentLight,
  "--color-ok": colors.ok,
  "--color-warning": colors.warning,
  "--color-error": colors.error,
  "--color-map-box-border": colors.mapBoxBorder,
  "--font-sans": fonts.sans,
  "--font-mono": fonts.mono,
  "--radius": radius,
};

/** Write the tokens as CSS custom properties on :root. */
export function applyTokens(root: HTMLElement = document.documentElement): void {
  for (const [k, v] of Object.entries(cssVars)) root.style.setProperty(k, v);
}
