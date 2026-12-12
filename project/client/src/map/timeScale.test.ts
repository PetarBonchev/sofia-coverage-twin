// Every rule and example of core/view/time-scale.
import { describe, expect, it } from "vitest";
import { colourFor, legend, limitsOf, mix, stepOf, WHITE } from "./timeScale";

const m = (min: number) => min * 60;
const L8 = m(8), MAX = m(40);

describe("time scale", () => {
  it("rule 2: 10 equal steps under the limit, yellow to orange", () => {
    expect(colourFor(m(0.5), L8, MAX)).toBe("#FCFDBF");                 // step 0
    expect(colourFor(L8, L8, MAX)).toBe("#FEA16E");                     // at the limit: step 9
    expect(stepOf(m(0.8), L8, MAX)).toEqual({ part: "under", step: 0 }); // (0, 0.8] is step 0
    expect(stepOf(m(0.81), L8, MAX)).toEqual({ part: "under", step: 1 });
    expect(stepOf(m(2.4), L8, MAX)).toEqual({ part: "under", step: 2 }); // (1.6, 2.4] — no float slip
    expect(colourFor(m(4), L8, MAX)).toBe(mix("#FCFDBF", "#FEA16E", 4 / 9));
  });

  it("rule 3: 10 equal steps from the limit to max, grey to almost white", () => {
    expect(colourFor(m(8.1), L8, MAX)).toBe("#969696");
    expect(colourFor(m(39.9), L8, MAX)).toBe("#F2F2F2");
    expect(stepOf(m(11.2), L8, MAX)).toEqual({ part: "over", step: 0 });   // (8, 11.2]
    expect(stepOf(m(11.3), L8, MAX)).toEqual({ part: "over", step: 1 });
  });

  it("rule 4: white at max, over the cutoff and unreachable", () => {
    expect(colourFor(MAX, L8, MAX)).toBe(WHITE);
    expect(colourFor(m(55), L8, MAX)).toBe(WHITE);
    expect(colourFor(null, L8, MAX)).toBe(WHITE);
    expect(colourFor(undefined, L8, MAX)).toBe(WHITE);
  });

  it("rule 5: a time of exactly 0 is step 0", () => {
    expect(stepOf(0, L8, MAX)).toEqual({ part: "under", step: 0 });
  });

  it("rule 1 and 7: colours are shares of the limit; a new limit recomputes steps, colours stay", () => {
    expect(colourFor(m(4), L8, MAX)).toBe(colourFor(m(7.5), m(15), MAX));    // both are step 4
    const a = legend(L8, MAX).map((s) => s.colour), b = legend(m(15), m(30)).map((s) => s.colour);
    expect(a).toEqual(b);
  });

  it("rule 6: the legend has both parts with the minutes for the current limit and max", () => {
    const l = legend(L8, MAX);
    expect(l).toHaveLength(20);
    expect(l[9]).toMatchObject({ part: "under", upTo: L8 });
    expect(l[19]).toMatchObject({ part: "over", upTo: MAX });
    expect(l[10].upTo).toBeCloseTo(m(11.2));
  });

  it("examples", () => {
    // limit 8, max 40: 4 min is step 4; 8 min is step 9
    expect(stepOf(m(4), L8, MAX)).toEqual({ part: "under", step: 4 });
    expect(stepOf(m(8), L8, MAX)).toEqual({ part: "under", step: 9 });
    // over-limit steps are 3.2 min: 9 min is step 0 (darkest grey), 39 min is step 9 (almost white)
    expect(stepOf(m(9), L8, MAX)).toEqual({ part: "over", step: 0 });
    expect(stepOf(m(39), L8, MAX)).toEqual({ part: "over", step: 9 });
    expect(colourFor(m(9), L8, MAX)).toBe("#969696");
    expect(colourFor(m(39), L8, MAX)).toBe("#F2F2F2");
    // limit 15: 8 min is step 5, lighter than with limit 8 (step 9)
    expect(stepOf(m(8), m(15), MAX)).toEqual({ part: "under", step: 5 });
    // unreachable → white
    expect(colourFor(null, L8, MAX)).toBe("#FFFFFF");
  });

  it("limits come from the scenario's parameters, else the server defaults", () => {
    expect(limitsOf({}, "ambulance")).toEqual({ limit: 480, max: 2400 });
    expect(limitsOf({}, "fire")).toEqual({ limit: 600, max: 2400 });
    expect(limitsOf({ limit_s: { ambulance: 900 }, cutoff: 1800 }, "ambulance")).toEqual({ limit: 900, max: 1800 });
  });
});
