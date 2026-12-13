// The one source of colours, fonts and sizes (core/view/style).
import { steps } from "./color";

export const colors = {
  background: "#F5F8FB",
  surface: "#FFFFFF",
  border: "#D8E1EA",
  muted: "#506176",
  text: "#172B42",
  accent: "#234EA0",
  accentLight: "#DFEBFF",
  ok: "#176344",
  warning: "#875400",
  error: "#A42034",
  mapBoxBorder: "#B7C7D7",
} as const;

export const fonts = {
  sans: '"Inter", system-ui, sans-serif',
  mono: '"JetBrains Mono", ui-monospace, monospace',
} as const;

export const radius = "4px";

/** Map colours (rule 8). The time scale is core/view/time-scale (P5-05). */
export const map = {
  station: { ambulance: "#103A80", fire: "#AE350A", added: "#6B28A2" },
  district: { road: colors.text, link: colors.accent, gateOk: colors.ok, gateOff: colors.error,
    outline: colors.accent, block: "#BFA0DE", edge: "#562283" },
  populationStops: ["#E9F5FB", "#7599DA", "#482779"],
  routes: { ambulance: "#234EA0", fire: "#AE350A" },
  compareStops: ["#5E3C99", "#F2F2F2", "#E66101"], // faster → no change → slower
  timeScale: {
    under: ["#126388", "#8ADAD6"],
    over: ["#FFCA62", "#933B23"],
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
  "--station-ambulance": map.station.ambulance,
  "--station-fire": map.station.fire,
  "--station-added": map.station.added,
  "--font-sans": fonts.sans,
  "--font-mono": fonts.mono,
  "--radius": radius,
};

/** Write the tokens as CSS custom properties on :root. */
export function applyTokens(root: HTMLElement = document.documentElement): void {
  for (const [k, v] of Object.entries(cssVars)) root.style.setProperty(k, v);
}

export const themes = {
  mist: { bg: "#DFE9F3", surface: "#EFF5FB", border: "#BBCDDD", accent: colors.accent, muted: "#42556C",
    light: "#D2E4FA", text: colors.text },
  sage: { bg: "#DFEAE3", surface: "#F1F6EF", border: "#B9CCC2", accent: "#17594E", muted: "#425A53",
    light: "#CEEADE", text: "#19372F" },
};
export type Theme = keyof typeof themes;
export const readTheme = (): Theme => localStorage.getItem("sct.theme") === "sage" ? "sage" : "mist";
export function setTheme(theme: Theme) {
  localStorage.setItem("sct.theme", theme);
  for (const [k, v] of Object.entries(themes[theme])) {
    document.documentElement.style.setProperty("--color-" + (k === "light" ? "accent-light" : k), v);
  }
}
