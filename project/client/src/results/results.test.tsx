// kpis/logic rules 3, 5, 6, 7 and core/view/layout rule 7 in the results panel.
import "../i18n";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MapViewProvider } from "../map/MapViewContext";
import { RunProvider } from "../run/RunContext";
import type { JobStatus } from "../run/runs";
import { ScenarioProvider } from "../scenario/ScenarioContext";
import { FullResults, ResultsPanel } from "../shell/ResultsPanel";
import { KpiProvider } from "./KpiContext";
import { RecommendProvider } from "../recommend/RecommendContext";
import { formatDiff, formatKpi, kpiLabel, lowestDistricts, type KpiResult, type Kpis } from "./kpis";

const area = (amb: number, fire: number, people = 1000) => ({
  ambulance: { reached_8: amb, reached_15: Math.min(100, amb + 30), avg_time_s: 600, p90_time_s: 900 },
  fire: { reached_10: fire, buildings_10: fire - 5, avg_time_s: 500, p90_time_s: 800 },
  white_spot_people: 120, people_present: people, residents: people,
});
const kpis: Kpis = {
  city: area(40.25, 70),
  districts: { 1: area(10, 60), 2: area(55, 80), 3: area(5, 90), 4: area(30, 20), 5: area(80, 50), 6: area(20, 40),
    7: { ...area(0, 0, 0), ambulance: { reached_8: null, reached_15: null, avg_time_s: null, p90_time_s: null } } } as never,
  headline: { ambulance: "reached_8", fire: "reached_10" },
};
const cell = (a: number, b: number, better: string) => ({ a, b, diff: Math.round((a - b) * 10) / 10, better });
const result: KpiResult = {
  data_version: "2026-12-11", kpis,
  district_names: { 1: { bg: "Средец", en: "Sredets" }, 3: { bg: "Лозенец", en: "Lozenets" } },
  baseline: { name: "now", kpis: { city: { ambulance: { reached_8: cell(40.3, 38.1, "better"), avg_time_s: cell(600, 645, "better") },
    fire: { reached_10: cell(70, 72.5, "worse") }, white_spot_people: cell(120, 120, "same") } as never, districts: {} } },
};

describe("kpi formats", () => {
  it("rule 5: names follow the limit in use", () => {
    expect(kpiLabel("reached_8")).toEqual({ key: "kpi.reached", params: { min: "8" } });
    expect(kpiLabel("buildings_12")).toEqual({ key: "kpi.buildings", params: { min: "12" } });
    expect(kpiLabel("avg_time_s").key).toBe("kpi.avg_time_s");
  });
  it("rule 6: percentages to 0.1, times as minutes and seconds", () => {
    expect(formatKpi("reached_8", 40.25)).toBe("40.3%");       // toFixed rounds the shown value
    expect(formatKpi("avg_time_s", 1020)).toBe("17:00 min");
    expect(formatKpi("p90_time_s", 61)).toBe("1:01 min");
    expect(formatKpi("reached_8", 71.44, "bg")).toBe("71,4 %");
    expect(formatKpi("white_spot_people", 12500, "bg")).toBe("12 500");
    expect(formatDiff("reached_8", 2.1, "bg")).toBe("+2,1 п.п.");
    expect(formatKpi("white_spot_people", 494803)).toBe("494,803");
    expect(formatKpi("reached_8", null)).toBe("–");
    expect(formatDiff("reached_8", 2.2)).toBe("+2.2 pp");
    expect(formatDiff("avg_time_s", -45)).toBe("−0:45");
    expect(formatDiff("white_spot_people", 0)).toBe("±0");
  });
  it("on a tie the longer average time comes first", () => {
    const tie = { ...kpis, districts: { 1: area(0, 50), 2: { ...area(0, 50), ambulance: { ...area(0, 50).ambulance, avg_time_s: 900 } } } } as Kpis;
    expect(lowestDistricts(tie, "ambulance").map((d) => d.id)).toEqual(["2", "1"]);
  });
  it("the lowest districts by the headline KPI, without districts that have no people", () => {
    expect(lowestDistricts(kpis, "ambulance").map((d) => d.id)).toEqual(["3", "1", "6", "4", "2"]);
    expect(lowestDistricts(kpis, "fire", 2).map((d) => d.id)).toEqual(["7", "4"]);
  });
});

function fakeJobs() {
  const calls: { process: string; inputs: Record<string, unknown> }[] = [];
  const cov = { data_version: "2026-12-11", street_time_s: { ambulance: {}, fire: {} } };
  return {
    calls,
    api: {
      submit: vi.fn(async (process: string, inputs: Record<string, unknown>) => {
        calls.push({ process, inputs });
        return { job_id: process, status: "done", progress: 1, data_version: "2026-12-11" } as JobStatus;
      }),
      status: vi.fn(),
      result: vi.fn(async (id: string) => (id === "kpis" ? result : cov)) as never,
    },
  };
}
const scenarios = { list: async () => [], save: async () => { throw new Error("no"); }, get: async () => { throw new Error("no"); },
  remove: async () => undefined } as never;

function ui(api: never, full = false) {
  render(
    <ScenarioProvider api={scenarios}><RunProvider api={api} pollMs={1}><KpiProvider api={api} pollMs={1}><MapViewProvider><RecommendProvider api={api}>
      {full ? <FullResults onClose={() => {}} /> : <ResultsPanel onExpand={() => {}} />}
    </RecommendProvider></MapViewProvider></KpiProvider></RunProvider></ScenarioProvider>);
  return () => act(async () => { await new Promise((r) => setTimeout(r, 20)); });
}

describe("results panel", () => {
  it("after a run shows the headline, the other KPIs, white spots and the lowest districts against Now", async () => {
    const j = fakeJobs();
    const flush = ui(j.api as never);
    expect(screen.getByTestId("results-empty")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Run a scenario" }));
    await flush();
    expect(j.calls.map((c) => c.process)).toEqual(["coverage", "kpis"]);
    expect(j.calls[1].inputs.baseline).toBe("now");                                // rule 7: default baseline
    const head = screen.getByTestId("headline-ambulance");
    expect(head).toHaveTextContent("Reached within 8 min");
    expect(head).toHaveTextContent("40.3%");
    expect(within(head).getByText("+2.2 pp")).toHaveClass("status-ok");
    const amb = screen.getByTestId("kpis-ambulance");
    expect(amb).toHaveTextContent("Average time10:00 min−0:45");
    expect(screen.getByText("People in white spots").closest("tr")).toHaveTextContent("120±0");
    const low = within(screen.getByTestId("lowest-districts")).getAllByRole("listitem").map((li) => li.textContent);
    expect(low).toEqual(["Lozenets5.0%", "Sredets10.0%", "District 620.0%", "District 430.0%", "District 255.0%"]);
  });

  it("rule 7: another baseline asks again", async () => {
    const j = fakeJobs();
    const flush = ui(j.api as never);
    fireEvent.click(screen.getByRole("button", { name: "Run a scenario" }));
    await flush();
    fireEvent.change(screen.getByLabelText("Compared with"), { target: { value: "snow" } });
    await flush();
    expect(j.calls.at(-1)).toMatchObject({ process: "kpis", inputs: { baseline: "snow" } });
  });

  it("the full Results screen shows both services and every district", async () => {
    const j = fakeJobs();
    const flush = ui(j.api as never, true);
    fireEvent.click(screen.getByRole("button", { name: "Run a scenario" }));
    await flush();
    expect(screen.getByTestId("kpis-ambulance")).toBeInTheDocument();
    expect(screen.getByTestId("kpis-fire")).toBeInTheDocument();
    expect(within(screen.getByTestId("headline-fire")).getByText("−2.5 pp")).toHaveClass("status-error");
    const rows = within(screen.getByTestId("district-table")).getAllByRole("row");
    expect(rows).toHaveLength(1 + 7);
  });
});
