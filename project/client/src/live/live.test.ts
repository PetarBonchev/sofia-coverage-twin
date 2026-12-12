// live/logic rule 5 on the client: when the live view shows and how its chart is framed.
import { describe, expect, it } from "vitest";
import { emptyScenario } from "../scenario/model";
import { alertsFor, frame, isNow, lines, yRange, type LivePoint, type LiveView } from "./live";

const at = new Date("2026-12-14T08:20:00Z");                 // 10:20 in Sofia

describe("when it shows", () => {
  it("rule 5: only for `now`: this hour, live weather, no changes", () => {
    const s = emptyScenario(at);
    expect(isNow(s, at)).toBe(true);
    expect(isNow({ ...s, weather: "snow" }, at)).toBe(false);
    expect(isNow({ ...s, time: "2026-12-14T11:00" }, at)).toBe(false);
    expect(isNow({ ...s, incidents: [{ location: [23.3, 42.7], ambulance: 1, fire: 0 }] }, at)).toBe(false);
    expect(isNow({ ...s, holiday: true }, at)).toBe(false);
  });
});

const p = (h: number, value: number | null, kind: LivePoint["kind"]): LivePoint =>
  ({ at: `2026-12-14T${String(h).padStart(2, "0")}:00:00+02:00`, kpi: "reached_8", value, kind });

describe("the chart", () => {
  it("is framed 24 hours back and 24 ahead", () => {
    const [a, b] = frame("2026-12-14T10:00:00+02:00");
    expect((b - a) / 3600e3).toBe(48);
    expect(new Date(a).toISOString()).toBe("2026-12-13T08:00:00.000Z");
  });
  it("past and forecast meet at now; missing values are left out", () => {
    const l = lines([p(8, 40, "past"), p(9, null, "past"), p(10, 42, "now"), p(11, 41, "forecast"), p(12, 39, "forecast")]);
    expect(l.past.map((x) => x.value)).toEqual([40, 42]);
    expect(l.ahead.map((x) => x.value)).toEqual([42, 41, 39]);
  });
  it("the y range holds the values on steps of 5, within 0–100", () => {
    expect(yRange([41.3, 48.1])).toEqual([35, 55]);
    expect(yRange([13.7, 14.2])).toEqual([10, 20]);
    expect(yRange([99])).toEqual([90, 100]);
    expect(yRange([])).toEqual([0, 100]);
  });
  it("alerts of the service, soonest first", () => {
    const v = { alerts: [{ service: "ambulance", at: "2026-12-15T09:00" }, { service: "fire", at: "2026-12-14T12:00" },
      { service: "ambulance", at: "2026-12-15T08:00" }] } as unknown as LiveView;
    expect(alertsFor(v, "ambulance").map((a) => a.at)).toEqual(["2026-12-15T08:00", "2026-12-15T09:00"]);
  });
});
