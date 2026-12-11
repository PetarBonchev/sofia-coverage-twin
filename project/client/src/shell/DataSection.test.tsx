import { render, screen, waitFor } from "@testing-library/react";
import { DataSection, type DataGroup } from "./DataSection";

const g = (group: string, age_s: number | null, interval_s: number | null, stale: boolean): DataGroup =>
  ({ group, source: group, fetched_at: age_s === null ? null : "2026-12-02T03:00:00+00:00", age_s, interval_s, stale, last_failure: null });

test("example: roads synced weekly, 9 days ago → '9 days old' in the warning colour", async () => {
  const load = async () => ({ groups: [g("roads", 9 * 86400, 7 * 86400, true), g("weather", 2 * 3600, 6 * 3600, false),
    g("population", 86400, null, false), g("districts", 86400, null, false)] });
  render(<DataSection load={load} />);
  const roads = await screen.findByText("9 days old");
  expect(roads).toHaveClass("status-warning");
  expect(screen.getByText("Roads")).toBeInTheDocument();
  expect(screen.getByText("2 h old")).toHaveClass("muted");
  expect(screen.getByText("2021 census")).toBeInTheDocument();
  expect(screen.queryByText("Districts")).toBeNull();
});

test("no badges: age is text only; a failed status call says so", async () => {
  render(<DataSection load={() => Promise.reject(new Error("x"))} />);
  await waitFor(() => expect(screen.getByText("Data ages could not be loaded.")).toBeInTheDocument());
});
