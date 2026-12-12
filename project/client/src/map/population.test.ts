// population/view rules 4-7 on the client.
import { describe, expect, it } from "vitest";
import { bandColour, bandOf, legendRows, populationPixels } from "./population";

const edges = [0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512];

describe("population view", () => {
  it("rule 6: the population scale, lightest for the fewest people", () => {
    expect(bandColour(0)).toBe("#FBEEDD");
    expect(bandColour(9)).toBe("#8A4A1C");
    expect(bandColour(4.5)).toBe("#F0A060");                              // the middle is orange
    const lum = (h: string) => [1, 3, 5].reduce((s, i) => s + parseInt(h.slice(i, i + 2), 16), 0);
    for (let k = 1; k < 10; k++) expect(lum(bandColour(k))).toBeLessThan(lum(bandColour(k - 1)));
  });

  it("rule 5: bands from the fixed quantile edges; no people are not coloured", () => {
    expect(bandOf(0.7, edges)).toBe(0);
    expect(bandOf(1, edges)).toBe(1);
    expect(bandOf(300, edges)).toBe(9);
    expect(bandOf(9999, edges)).toBe(9);
    const px = populationPixels(new Uint16Array([7, 3000, 65535]), edges, 65535);   // tenths: 0.7, 300 people
    expect([...px.slice(0, 4)]).toEqual([0xFB, 0xEE, 0xDD, 255]);
    expect([...px.slice(4, 8)]).toEqual([0x8A, 0x4A, 0x1C, 255]);
    expect(px[11]).toBe(0);
  });

  it("rule 7: the legend lists each band with its range", () => {
    const rows = legendRows(edges);
    expect(rows).toHaveLength(10);
    expect(rows[0]).toMatchObject({ from: 0.5, to: 1 });
    expect(rows[9]).toMatchObject({ from: 256, to: 512, colour: "#8A4A1C" });
  });
});
