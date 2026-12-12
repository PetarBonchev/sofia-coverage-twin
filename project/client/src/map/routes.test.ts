// scenarios/view rules 1-2 and its example.
import { describe, expect, it } from "vitest";
import { drawnRoutes, halfway, type DispatchResult } from "./routes";
import { addIncident, moveIncident, removeIncident, setNeeds } from "../scenario/incidents";

const line = (k: number): [number, number][] => [[23.3 + k / 100, 42.7], [23.32, 42.69]];
// the spec's example: A sends 2 fire crews (240 s), B sends 1 (400 s); C reaches in 520 s; D cannot reach
const example: DispatchResult = { data_version: "v", dispatches: [{ incident: 0, location: [23.32, 42.69],
  ambulance: { assigned: [], first_arrival_s: null, full_arrival_s: null, missing: 0, stations: [] },
  fire: {
    assigned: [{ station: "A", crews: 2, arrival_s: 240, route: [1], line: line(1) }, { station: "B", crews: 1, arrival_s: 400, route: [2], line: line(2) }],
    first_arrival_s: 240, full_arrival_s: 400, missing: 0,
    stations: [{ station: "A", time_s: 240, route: [1], line: line(1), free_crews: 0 }, { station: "B", time_s: 400, route: [2], line: line(2), free_crews: 1 },
      { station: "C", time_s: 520, route: [3], line: line(3), free_crews: 2 }, { station: "D", time_s: null, route: [], line: [], free_crews: 1 }],
  } }] };

describe("routes", () => {
  it("rule 1: the stations that send crews, labelled with crews and arrival", () => {
    const r = drawnRoutes(example, false);
    expect(r.map((x) => [x.station, x.crews, x.time_s, x.faded])).toEqual([["A", 2, 240, false], ["B", 1, 400, false]]);
    expect(r.every((x) => x.service === "fire")).toBe(true);
  });

  it("rule 2: with all stations on, the other reachable ones are faded under them", () => {
    const r = drawnRoutes(example, true);
    expect(r.map((x) => [x.station, x.faded, x.time_s])).toEqual([["C", true, 520], ["A", false, 240], ["B", false, 400]]);
  });

  it("a label sits halfway along its route", () => {
    expect(halfway([[0, 0], [2, 0]])).toEqual([1, 0]);
    expect(halfway([[0, 0], [10, 0]], 0.4)).toEqual([4, 0]);
  });

  it("incidents: add, crews needed, move, remove", () => {
    let l = addIncident([], [23.1234567, 42.7], 1, 2);
    expect(l).toEqual([{ location: [23.123457, 42.7], ambulance: 1, fire: 2 }]);
    l = setNeeds(l, 0, 0, 99);
    expect(l[0]).toMatchObject({ ambulance: 0, fire: 20 });
    l = moveIncident(l, 0, [23.2, 42.6]);
    expect(l[0].location).toEqual([23.2, 42.6]);
    expect(removeIncident(l, 0)).toEqual([]);
  });
});
