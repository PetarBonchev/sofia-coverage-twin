// compare/logic rules 3-5 and the difference scale (core/view/style rule 8) on the client.
import { describe, expect, it } from "vitest";
import { emptyScenario, type SavedScenario } from "../scenario/model";
import { compareInputs, diffColour, diffColours, FASTER, SAME, savedOrder, sideKey, sideOf, SLOWER, twinAvailable } from "./compare";

const a = emptyScenario(new Date("2026-12-14T06:00:00Z"));
const withWorks = { ...a, works: [{ segment: 5, state: "full" as const, direction: "both" as const }] };

describe("what B is", () => {
  it("rule 4: the twin needs a change in A", () => {
    expect(twinAvailable(a)).toBe(false);
    expect(twinAvailable(withWorks as never)).toBe(true);
  });
  it("rules 3 and 5: the request names the twin, a reference or a saved scenario", () => {
    expect(compareInputs(a, { kind: "twin" })).toEqual({ a: { scenario: a }, b: "twin" });
    expect(compareInputs(a, { kind: "reference", name: "snow" }).b).toEqual({ reference: "snow" });
    expect(compareInputs(a, { kind: "saved", id: "s1" }).b).toEqual({ scenario_id: "s1" });
  });
  it("a side survives the picker", () => {
    for (const s of [{ kind: "twin" }, { kind: "reference", name: "rush_hour" }, { kind: "saved", id: "x:y" }] as const)
      expect(sideOf(sideKey(s))).toEqual(s);
  });
  it("saved scenarios marked as references come first", () => {
    const s = (id: string, ref: boolean, at: string) => ({ id, is_reference: ref, created_at: at }) as SavedScenario;
    expect(savedOrder([s("a", false, "2026-12-01"), s("b", true, "2026-11-01"), s("c", false, "2026-12-05")]).map((x) => x.id))
      .toEqual(["b", "c", "a"]);
  });
});

describe("the difference scale", () => {
  it("faster is purple, slower orange, no change grey; full at 5 min", () => {
    expect(diffColour(0)).toBe(SAME);
    expect(diffColour(-8)).toBe(SAME);
    expect(diffColour(-300)).toBe(FASTER);
    expect(diffColour(900)).toBe(SLOWER);
    expect(diffColour(null)).toBeNull();
    const half = diffColour(150)!;
    expect(half).not.toBe(SAME);
    expect(half).not.toBe(SLOWER);
  });
  it("streets only in one of the two get no colour", () => {
    expect(diffColours({ "1": -400, "2": null, "3": 0 })).toEqual([[1, FASTER], [3, SAME]]);
  });
});
