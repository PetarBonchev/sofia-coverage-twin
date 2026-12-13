// coverage/view rule 2 on the client: decoding the cell times and painting them.
import { describe, expect, it } from "vitest";
import { areaPixels, decodeTimes } from "./areas";

const b64 = (v: number[]) => btoa(String.fromCharCode(...v.flatMap((x) => [x & 255, x >> 8])));

describe("areas view", () => {
  it("decodes little-endian 16-bit times", () => {
    expect([...decodeTimes(b64([0, 480, 65534, 65535, 1000]))]).toEqual([0, 480, 65534, 65535, 1000]);
  });

  it("paints each cell with the time scale; outside is transparent, not reached is white", () => {
    const px = areaPixels(new Uint16Array([0, 480, 540, 65535, 65534]), 480, 2400, 65534, 65535);
    const at = (i: number) => [...px.slice(i * 4, i * 4 + 4)];
    expect(at(0)).toEqual([0x12, 0x63, 0x88, 255]);         // step 0
    expect(at(1)).toEqual([0x8A, 0xDA, 0xD6, 255]);         // at the limit
    expect(at(2)).toEqual([0xFF, 0xCA, 0x62, 255]);         // first grey step
    expect(at(3)).toEqual([255, 255, 255, 255]);            // white spot
    expect(at(4)[3]).toBe(0);                               // outside the city
  });
});
