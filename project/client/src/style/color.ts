// Colour mixing in linear sRGB (CSS `srgb-linear`): decode gamma, mix, encode.

export type RGB = [number, number, number];

export function hexToRgb(hex: string): RGB {
  const h = hex.replace("#", "");
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)) as RGB;
}

export function rgbToHex([r, g, b]: RGB): string {
  return "#" + [r, g, b].map((v) => Math.round(Math.min(255, Math.max(0, v))).toString(16).padStart(2, "0")).join("").toUpperCase();
}

const toLinear = (c: number) => {
  const s = c / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
};
const toGamma = (l: number) => 255 * (l <= 0.0031308 ? l * 12.92 : 1.055 * l ** (1 / 2.4) - 0.055);

/** The linear sRGB mix of `a` and `b` at `t` (0 = a, 1 = b). */
export function mix(a: string, b: string, t: number): string {
  const x = hexToRgb(a).map(toLinear);
  const y = hexToRgb(b).map(toLinear);
  return rgbToHex(x.map((v, i) => toGamma(v + (y[i] - v) * t)) as RGB);
}

/** A mix along several stops spread evenly over 0..1. */
export function mixStops(stops: string[], t: number): string {
  if (t <= 0) return stops[0].toUpperCase();
  if (t >= 1) return stops[stops.length - 1].toUpperCase();
  const span = 1 / (stops.length - 1);
  const i = Math.min(stops.length - 2, Math.floor(t / span));
  return mix(stops[i], stops[i + 1], (t - i * span) / span);
}

/** `n` steps; step k takes the mix at k / (n - 1). */
export function steps(stops: string[], n = 10): string[] {
  return Array.from({ length: n }, (_, k) => mixStops(stops, k / (n - 1)));
}
