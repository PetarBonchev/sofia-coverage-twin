// scenarios/data `stations`: add, move, remove, set crews, applied in list order.
import { describe, expect, it } from "vitest";
import { addStation, effectiveStations, lastAddedId, moveStation, removeStation, setCrews, withoutRecommended, type BaseStation, type StationChange } from "./stations";

const base: BaseStation[] = [
  { id: "a1", service: "ambulance", name: "Center", location: [23.32, 42.69], crews_total: 3 },
  { id: "f1", service: "fire", name: "Fire 1", location: [23.3, 42.7], crews_total: 2 },
];

describe("station changes", () => {
  it("add places a new station with ids new1, new2 in order", () => {
    let c = addStation([], "fire", [23.4000004, 42.65], 2);
    c = addStation(c, "ambulance", [23.41, 42.66]);
    expect(c[0]).toEqual({ action: "add", service: "fire", location: [23.4, 42.65], crews: 2 });
    expect(lastAddedId(c)).toBe("new2");
    const s = effectiveStations(base, c);
    expect(s.map((x) => x.id)).toEqual(["a1", "f1", "new1", "new2"]);
    expect(s[2]).toMatchObject({ service: "fire", crews: 2, added: true, name: null });
  });

  it("move keeps one move per station, and moves an added station's add", () => {
    let c = moveStation([], "a1", [23.33, 42.7]);
    c = moveStation(c, "a1", [23.34, 42.71]);
    expect(c).toEqual([{ action: "move", id: "a1", location: [23.34, 42.71] }]);
    c = addStation(c, "fire", [23.4, 42.65]);
    c = moveStation(c, "new1", [23.5, 42.6]);
    expect(c).toHaveLength(2);
    expect(effectiveStations(base, c).find((s) => s.id === "new1")!.location).toEqual([23.5, 42.6]);
    expect(effectiveStations(base, c).find((s) => s.id === "a1")!.moved).toBe(true);
  });

  it("set crews: one change per station, busy at most the crews, back to base drops it", () => {
    let c = setCrews([], base, "a1", 5, 2);
    c = setCrews(c, base, "a1", 4, 9);
    expect(c).toEqual([{ action: "set_crews", id: "a1", crews: 4, busy: 4 }]);
    expect(effectiveStations(base, c)[0]).toMatchObject({ crews: 4, busy: 4, crewsChanged: true });
    expect(setCrews(c, base, "a1", 3, 0)).toEqual([]);
    expect(setCrews([], base, "f1", 99, 0)[0]).toMatchObject({ crews: 50 });
    // an added station's crews live in its add while none are busy
    c = addStation([], "fire", [23.4, 42.65], 1);
    expect(setCrews(c, base, "new1", 3, 0)).toEqual([{ action: "add", service: "fire", location: [23.4, 42.65], crews: 3 }]);
    expect(setCrews(c, base, "new1", 3, 1)).toHaveLength(2);
  });

  it("remove drops a base station's other changes; removing an added one takes it back", () => {
    let c = setCrews(moveStation([], "a1", [23.3, 42.6]), base, "a1", 5, 0);
    c = removeStation(c, "a1");
    expect(c).toEqual([{ action: "remove", id: "a1" }]);
    expect(effectiveStations(base, c).map((s) => s.id)).toEqual(["f1"]);
    c = addStation(addStation([], "fire", [1, 1]), "ambulance", [2, 2]);
    c = setCrews(c, base, "new2", 2, 1);
    c = removeStation(c, "new1");
    expect(c).toEqual([{ action: "add", service: "ambulance", location: [2, 2], crews: 1 },
      { action: "set_crews", id: "new1", crews: 2, busy: 1 }]);
    expect(effectiveStations(base, c).find((s) => s.id === "new1")).toMatchObject({ service: "ambulance", busy: 1 });
  });

  it("taking back a recommendation drops its adds, moves and changes to them; the user's own adds move down", () => {
    const rec = { origin: "recommend" as const };
    const changes: StationChange[] = [
      { action: "add", service: "fire", location: [23.3, 42.7], crews: 1 },                 // new1, the user's
      { action: "add", service: "fire", location: [23.31, 42.7], crews: 1, ...rec },        // new2
      { action: "move", id: "a01", location: [23.32, 42.7], ...rec },
      { action: "set_crews", id: "new2", crews: 3, busy: 1 },                                // the user edited new2: goes with it
      { action: "add", service: "ambulance", location: [23.33, 42.7], crews: 2 },            // new3, the user's: becomes new2
      { action: "set_crews", id: "new3", crews: 4, busy: 0 },
    ];
    expect(withoutRecommended(changes)).toEqual([
      { action: "add", service: "fire", location: [23.3, 42.7], crews: 1 },
      { action: "add", service: "ambulance", location: [23.33, 42.7], crews: 2 },
      { action: "set_crews", id: "new2", crews: 4, busy: 0 },
    ]);
  });
});

