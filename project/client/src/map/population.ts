// population/view: 10 bands with fixed quantile edges, in the population scale of core/view/style.
import { map } from "../style/tokens";
import { mixStops } from "../style/color";

export const POP_SCALE = map.populationStops;

export function bandColour(k: number): string {
  return mixStops([...POP_SCALE], k / 9);
}

/** The band of a value: edges are the 11 quantile edges (rule 5); below the first is band 0, above the last band 9. */
export function bandOf(v: number, edges: number[]): number {
  let k = 0;
  for (let i = 1; i < edges.length - 1; i++) if (v >= edges[i]) k = i;
  return k;
}

/** RGBA pixels: values are tenths of a person; `empty` cells are transparent (rule 5). */
export function populationPixels(v: Uint16Array, edges: number[], empty: number): Uint8ClampedArray {
  const px = new Uint8ClampedArray(v.length * 4);
  const rgb = Array.from({ length: 10 }, (_, k) => {
    const h = bandColour(k);
    return [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
  });
  for (let i = 0; i < v.length; i++) {
    if (v[i] === empty) continue;
    const c = rgb[bandOf(v[i] / 10, edges)];
    px.set([c[0], c[1], c[2], 255], i * 4);
  }
  return px;
}

/** Legend rows (rule 7): each band with its range in people per 100 m point. */
export function legendRows(edges: number[]): { colour: string; from: number; to: number }[] {
  const r = (x: number) => (x < 10 ? Math.round(x * 10) / 10 : Math.round(x));
  return Array.from({ length: 10 }, (_, k) => ({ colour: bandColour(k), from: r(edges[k]), to: r(edges[k + 1]) }));
}
