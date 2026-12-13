// scenarios/data `works` and core/logic/travel-time/works rule 4 on the client.
import { describe, expect, it } from "vitest";
import { heading, removeWorks, toggleWorks, setDirection, setState, worksIndex, type Segment } from "./works";

const fwd: Segment = { id: 10, from: 1, to: 2, coords: [[23.3, 42.69], [23.31, 42.7]] };
const back: Segment = { id: 11, from: 2, to: 1, coords: [[23.31, 42.7], [23.3, 42.69]] };

describe("works", () => {
  it("a click closes the street as the draft says; a second click on either direction opens it again", () => {
    const a = toggleWorks([], fwd, back, { state: "full", direction: "both" });
    expect(a).toEqual({ works: [{ segment: 10, state: "full", direction: "both" }], index: 0 });
    expect(worksIndex(a.works, back, fwd)).toBe(0);
    expect(toggleWorks(a.works, back, fwd, { state: "full", direction: "both" })).toEqual({ works: [], index: null });
    expect(toggleWorks([], fwd, back, { state: "partial", direction: "one" }).works).toEqual([{ segment: 10, state: "partial", direction: "one" }]);
  });

  it("partial or full; one direction names that direction's segment; remove", () => {
    let w = toggleWorks([], fwd, back, { state: "full", direction: "both" }).works;
    w = setState(w, 0, "partial");
    w = setDirection(w, 0, "one", back.id);
    expect(w).toEqual([{ segment: 11, state: "partial", direction: "one" }]);
    expect(removeWorks(w, 0)).toEqual([]);
  });

  it("headings of the two directions are opposite", () => {
    expect(heading(fwd.coords)).toBe("NE");
    expect(heading(back.coords)).toBe("SW");
    expect(heading([[23.3, 42.7], [23.3, 42.6]])).toBe("S");
  });
});
