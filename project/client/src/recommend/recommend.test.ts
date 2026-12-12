// recommend/logic on the client: the request (Input), labels, rule 5 and using the result.
import { describe, expect, it } from "vitest";
import { emptyScenario } from "../scenario/model";
import { bestSpots, clampK, recommendInputs, spotLabel, stationLabel, stationsToUse, textParams, type RecResult } from "./recommend";

const s = emptyScenario(new Date("2026-12-14T06:00:00Z"));

describe("the request", () => {
  it("k is not sent in redesign; new crews only in add", () => {
    expect(recommendInputs({ service: "ambulance", mode: "add", k: 2, new_crews: 1 }, s)).toEqual(
      { service: "ambulance", mode: "add", k: 2, new_crews: 1, scenario: s });
    expect(recommendInputs({ service: "fire", mode: "move", k: 3, new_crews: 4 }, s)).toEqual(
      { service: "fire", mode: "move", k: 3, scenario: s });
    expect(recommendInputs({ service: "fire", mode: "redesign", k: 3, new_crews: 4 }, s)).toEqual(
      { service: "fire", mode: "redesign", scenario: s });
  });
  it("k stays between 1 and 10", () => {
    expect([clampK(0), clampK(2.4), clampK(99)]).toEqual([1, 2, 10]);
  });
});

const station = (x: number, spots: RecResult["stations"][number]["spots"]) =>
  ({ ideal_point: x, location: [23.3, 42.7] as [number, number], moves: null, gain: 1.5, spots, no_spot: !spots?.length });
const result = {
  stations: [station(7, [{ id: "w1", kind: "parking", location: [23.31, 42.7], distance_m: 400, gain: 1.2 },
    { id: "w2", kind: "free_land", location: [23.29, 42.7], distance_m: 700, gain: 0.9 }]), station(9, [])],
  scenario_after: { ...s, stations: [{ action: "add", service: "ambulance", location: [23.3, 42.7], crews: 1 }] },
  scenario_after_spots: { ...s, stations: [{ action: "add", service: "ambulance", location: [23.31, 42.7], crews: 1 }] },
} as unknown as RecResult;

describe("the answer", () => {
  it("rule 4: labels for stations and their real spots, best first", () => {
    expect([stationLabel(0), spotLabel(0, 0), spotLabel(0, 1), spotLabel(1, 2)]).toEqual(["1", "1a", "1b", "2c"]);
  });
  it("rule 5: a station with no real spot has none", () => {
    expect(bestSpots(result).map((x) => x?.id ?? null)).toEqual(["w1", null]);
  });
  it("using it puts the stations at the ideal points or at the best real spots", () => {
    expect(stationsToUse(result, "ideal")[0]).toMatchObject({ location: [23.3, 42.7] });
    expect(stationsToUse(result, "spots")[0]).toMatchObject({ location: [23.31, 42.7] });
  });
  it("rule 10: the spot kind is translated; a district without a name is named by id", () => {
    const p = textParams({ message_key: "x", params: { place: null, district_id: 12, spot_kind: "parking", people: 5 } },
      (k) => `kind:${k}`, (id) => `District ${id}`);
    expect(p).toMatchObject({ place: "District 12", spot_kind: "kind:parking", people: 5 });
  });
});
