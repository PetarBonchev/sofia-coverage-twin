// The coverage run (core/api/conventions rule 5; usability rule 2) and street colours (coverage/view rule 1).
import { act, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { streetColours } from "../map/StreetColours";
import { ScenarioProvider, useScenario } from "../scenario/ScenarioContext";
import { RunProvider, useRun } from "./RunContext";
import type { JobStatus } from "./runs";

const scenarios = { list: async () => [], save: async () => { throw new Error("no"); }, get: async () => { throw new Error("no"); },
  remove: async () => undefined } as never;

function fakeJobs(steps: JobStatus["status"][], result = { data_version: "2026-12-11", street_time_s: { ambulance: { 1: 60 }, fire: { 1: 90 } } }) {
  const calls: unknown[] = [];
  let i = 0;
  return {
    calls,
    api: {
      submit: vi.fn(async (_p: string, inputs: Record<string, unknown>) => { calls.push(inputs); i = 0;
        return { job_id: `j${calls.length}`, status: "queued", progress: 0, data_version: "2026-12-11" } as JobStatus; }),
      status: vi.fn(async (id: string) => { const st = steps[Math.min(i++, steps.length - 1)];
        return { job_id: id, status: st, progress: st === "done" ? 1 : 0.5, data_version: "2026-12-11",
          ...(st === "failed" ? { error: { code: "invalid_weather", message_key: "error.invalid_weather", params: {} } } : {}) } as JobStatus; }),
      result: vi.fn(async () => result) as never,
    },
  };
}

function Probe() {
  const r = useRun();
  const s = useScenario();
  return (
    <>
      <output data-testid="p">{`${r.status}|${r.computing}|${r.result ? Object.keys(r.result.street_time_s.ambulance).length : "-"}|${r.error?.body.code ?? ""}`}</output>
      <button onClick={r.run}>run</button>
      <button onClick={() => s.edit({ weather: "snow" })}>snow</button>
    </>
  );
}

async function setup(api: never) {
  render(<ScenarioProvider api={scenarios}><RunProvider api={api} pollMs={1}><Probe /></RunProvider></ScenarioProvider>);
  const p = () => screen.getByTestId("p").textContent;
  const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 20)); });
  return { p, flush };
}

describe("coverage run", () => {
  it("does nothing until asked, then submits, follows the job and keeps the result", async () => {
    const j = fakeJobs(["running", "done"]);
    const { p, flush } = await setup(j.api as never);
    expect(p()).toBe("idle|false|-|");
    await act(async () => screen.getByText("run").click());
    await flush();
    expect(p()).toBe("done|false|1|");
    expect(j.calls[0]).toMatchObject({ scenario: { weather: "live" } });
  });

  it("after the first run every scenario change runs again", async () => {
    const j = fakeJobs(["done"]);
    const { flush } = await setup(j.api as never);
    await act(async () => screen.getByText("run").click());
    await flush();
    await act(async () => screen.getByText("snow").click());
    await flush();
    expect(j.calls).toHaveLength(2);
    expect(j.calls[1]).toMatchObject({ scenario: { weather: "snow" } });
  });

  it("a failed job reports its error and the old result stays", async () => {
    const j = fakeJobs(["done"]);
    const { p, flush } = await setup(j.api as never);
    await act(async () => screen.getByText("run").click());
    await flush();
    j.api.status.mockImplementation(async (id: string) => ({ job_id: id, status: "failed", progress: 0, data_version: null,
      error: { code: "invalid_weather", message_key: "error.invalid_weather", params: {} } }) as JobStatus);
    await act(async () => screen.getByText("snow").click());
    await flush();
    expect(p()).toBe("failed|false|1|invalid_weather");
  });
});

describe("street colours", () => {
  it("colour every street by its time with the time scale; unreachable is white", () => {
    expect(streetColours({ 1: 0, 2: 480, 3: 540, 4: null, 5: 2400 }, 480, 2400)).toEqual([
      [1, "#FCFDBF"], [2, "#FEA16E"], [3, "#969696"], [4, "#FFFFFF"], [5, "#FFFFFF"]]);
  });
});
