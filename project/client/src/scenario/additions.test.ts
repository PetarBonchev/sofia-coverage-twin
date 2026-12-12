// future-district/data rules 2, 7 on the client.
import { describe, expect, it } from "vitest";
import { movePreset, normalise, placePreset, presetSquare, removeAddition, rotatePreset } from "./additions";

describe("placing presets", () => {
  it("rule 7: place, move and rotate; rotation in whole degrees", () => {
    let a = placePreset([], "block_quarter", [23.4000001, 42.63], 370);
    expect(a).toEqual([{ kind: "preset", type: "block_quarter", location: [23.4, 42.63], rotation: 10 }]);
    a = rotatePreset(a, 0, -15);
    expect(a[0]).toMatchObject({ rotation: 345 });
    a = movePreset(a, 0, [23.41, 42.64]);
    expect(a[0]).toMatchObject({ location: [23.41, 42.64] });
    expect(removeAddition(a, 0)).toEqual([]);
    expect(normalise(-90)).toBe(270);
  });

  it("rule 2: the square has the type's size; rotating turns it clockwise about the centre", () => {
    const sq = presetSquare("block_district", [23.4, 42.63], 0);
    const width = (sq[1][0] - sq[0][0]) * 111_320 * Math.cos((42.63 * Math.PI) / 180);
    expect(width).toBeCloseTo(1000, 0);
    const turned = presetSquare("single_block", [23.4, 42.63], 90);
    // turned 90° clockwise, the north-west corner goes to the north-east
    const ne = presetSquare("single_block", [23.4, 42.63], 0)[1];
    expect(turned[0][0]).toBeCloseTo(ne[0], 6);
    expect(turned[0][1]).toBeCloseTo(ne[1], 6);
  });
});
