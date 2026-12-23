// future-district/data rule 8: the placing queue, and the additions job behind it.
import { act, render, waitFor } from "@testing-library/react";
import type { runsApi } from "../run/runs";
import { ScenarioProvider, useScenario } from "./ScenarioContext";
import { DistrictProvider, keepUnchanged, useDistrict, type AddedMap, type Space } from "./DistrictContext";
import { inSquare, placePreset } from "./additions";

const FREE: Space = { built_share: 0, limit: 0.05, free: true };
const tick = () => act(async () => { await new Promise((r) => setTimeout(r, 5)); });

function setup() {
  const checks: ((s: Space) => void)[] = [];
  const jobs: { additions: unknown[]; finish: () => void }[] = [];
  const api = {
    submit: async (_: string, inputs: Record<string, unknown>) => {
      const additions = (inputs.scenario as { additions: unknown[] }).additions;
      await new Promise<void>((r) => jobs.push({ additions, finish: r }));
      return { job_id: String(additions.length), status: "done", progress: 1, data_version: null };
    },
    status: async () => { throw new Error("not polled"); },
    result: async (id: string) => ({ roads: [], buildings: [], notices: [],
      gates: Array.from({ length: Number(id) }, (_, i) => ({ addition: i, gate: 0, lon: 0, lat: 0, connected: true })) }),
  } as unknown as typeof runsApi;
  const now = {} as { d: ReturnType<typeof useDistrict>; s: ReturnType<typeof useScenario> };
  const Probe = () => { now.d = useDistrict(); now.s = useScenario(); return null; };
  render(<ScenarioProvider><DistrictProvider load={async () => ({ features: [] })} jobs={api} pollMs={1}
    space={() => new Promise((r) => checks.push(r))}><Probe /></DistrictProvider></ScenarioProvider>);
  return { now, checks, jobs };
}
const lons = (now: { s: ReturnType<typeof useScenario> }) => now.s.scenario.additions.map((a) => a.kind === "preset" && a.location[0]);

test("clicks queue: they show at once, join in click order, and a refused one drops out alone", async () => {
  const { now, checks } = setup();
  await tick();
  act(() => now.d.choose({ type: "house_street", rotation: 0 }));
  act(() => { now.d.place([23.1, 42.6]); now.d.place([23.2, 42.6]); now.d.place([23.3, 42.6]); now.d.place([23.3, 42.6]); });
  expect(now.d.queue.map((q) => q.at[0])).toEqual([23.1, 23.2, 23.3]);       // a double click places one
  await act(async () => { checks[2](FREE); checks[1]({ ...FREE, built_share: 0.2, free: false }); });
  expect(lons(now)).toEqual([]);                                             // the first is still being checked
  await act(async () => { checks[0](FREE); });
  await tick();
  expect(lons(now)).toEqual([23.1, 23.3]);
  expect(now.d.queue).toEqual([]);
  expect(now.d.refused?.built_share).toBe(0.2);
  act(() => now.s.undo());
  expect(lons(now)).toEqual([23.1]);                                         // each is its own undo step
});

test("a new scenario drops what is still queued", async () => {
  const { now, checks } = setup();
  await tick();
  act(() => now.d.choose({ type: "park", rotation: 0 }));
  act(() => now.d.place([23.1, 42.6]));
  act(() => now.s.newScenario());
  await act(async () => { checks[0](FREE); });
  await tick();
  expect(lons(now)).toEqual([]);
});

test("the newest list replaces the job before it, and drawn districts stay meanwhile", async () => {
  const { now, checks, jobs } = setup();
  await tick();
  act(() => now.d.choose({ type: "park", rotation: 0 }));
  const put = async (lon: number) => { act(() => now.d.place([lon, 42.6])); await act(async () => { checks.at(-1)!(FREE); }); await tick(); };
  await put(23.1);
  await act(async () => jobs[0].finish());
  await waitFor(() => expect(now.d.waiting).toEqual([]));
  await put(23.2);
  await put(23.3);
  expect(jobs.map((j) => j.additions.length)).toEqual([1, 2, 3]);
  expect(now.d.waiting).toEqual([1, 2]);                                     // the first is still drawn
  expect(now.d.added?.gates.length).toBe(1);
  await act(async () => jobs[1].finish());                                   // too late: a newer list is on its way
  await tick();
  expect(now.d.waiting).toEqual([1, 2]);
  await act(async () => jobs[2].finish());
  await waitFor(() => expect(now.d.waiting).toEqual([]));
  expect(now.d.added?.gates.length).toBe(3);
});

test("removing one keeps the others' geometry at their new places", () => {
  const list = placePreset(placePreset([], "park", [23.1, 42.6], 0), "park", [23.2, 42.6], 0);
  const gate = (addition: number) => ({ addition, gate: 0, lon: 0, lat: 0, connected: true });
  const added: AddedMap = { roads: [], buildings: [], gates: [gate(0), gate(1)], notices: [{ code: "x", message_key: "x", params: { addition: 1 } }] };
  const kept = keepUnchanged(added, list, [list[1]]);
  expect(kept.gates).toEqual([gate(0)]);
  expect(kept.notices[0].params.addition).toBe(0);
});

test("a point in a turned square", () => {
  const a = { type: "park" as const, at: [23.3, 42.6] as [number, number], rotation: 45 };
  expect(inSquare([23.3, 42.6 + 340 / 111_320], a)).toBe(true);              // the corner of the 500 m square, now due north
  expect(inSquare([23.3, 42.6 + 340 / 111_320], { ...a, rotation: 0 })).toBe(false);
});
