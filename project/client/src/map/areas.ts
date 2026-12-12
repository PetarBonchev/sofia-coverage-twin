// coverage/view rule 2: the areas view paints every map cell by its time (core/view/time-scale).
import { colourFor } from "./timeScale";

export function decodeTimes(b64: string): Uint16Array {
  const bin = atob(b64);
  const out = new Uint16Array(bin.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = bin.charCodeAt(2 * i) | (bin.charCodeAt(2 * i + 1) << 8);   // little endian
  return out;
}

/** RGBA pixels, one per cell: outside the city is transparent, not reached is white. */
export function areaPixels(v: Uint16Array, limit: number, max: number, outside: number, notReached: number): Uint8ClampedArray {
  const px = new Uint8ClampedArray(v.length * 4);
  const cache = new Map<number, [number, number, number]>();
  for (let i = 0; i < v.length; i++) {
    const t = v[i];
    if (t === outside) continue;                               // alpha stays 0
    let c = cache.get(t);
    if (!c) {
      const hex = colourFor(t === notReached ? null : t, limit, max);
      c = [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16)];
      cache.set(t, c);
    }
    px.set([c[0], c[1], c[2], 255], i * 4);
  }
  return px;
}
