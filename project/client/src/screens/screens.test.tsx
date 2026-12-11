import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import i18n from "../i18n";
import { DataSourcesScreen, type SourceRow } from "./DataSourcesScreen";
import { SettingsScreen, type StationsInfo } from "./SettingsScreen";

const info: StationsInfo = {
  data_version: "2026-12-11",
  stations: [
    { id: "a01", service: "ambulance", name: "Stochna gara", crews_list: 2, crews_total: 2, location: [23.3, 42.7], check: "matched" },
    { id: "f01", service: "fire", name: "01 RSPBZN", crews_list: 2, crews_total: 3, location: [23.3, 42.7], check: "matched" },
  ],
  differences: [{ kind: "osm_only", service: "fire", station_id: null, osm_id: "n1", osm_name: "PBS Letishte" }],
};

const row = (source: string, extra: Partial<SourceRow>): SourceRow => ({
  source, how: "api", interval_s: null, fetched_at: null, age_s: null, stale: false, status: "never",
  last_failure: null, error: null, ...extra,
});

test("data sources: status in words, age in the warning colour when stale, station differences", async () => {
  const sources = async () => ({
    sources: [
      row("osm", { how: "geofabrik", interval_s: 604800, age_s: 9 * 86400, stale: true, status: "ok" as const,
        fetched_at: "2026-12-02T03:00:00Z" }),
      row("open_meteo", { interval_s: 21600, age_s: 7 * 3600, stale: true, status: "failed" as const, error: "timeout",
        fetched_at: "2026-12-11T03:00:00Z" }),
      row("population", { how: "file", age_s: 3600, status: "ok" as const, fetched_at: "2026-12-11T09:00:00Z" }),
      row("routes_api", {}),
    ],
    versions: [{ id: "2026-12-07", saved_scenarios: 2 }], keep_weeks: 8,
  });
  render(<DataSourcesScreen loadSources={sources} loadStations={async () => info} />);
  const table = await screen.findByTestId("sources-table");
  const osm = within(table).getByText("OpenStreetMap").closest("tr")!;
  expect(within(osm).getByText("9 days old")).toHaveClass("status-warning");
  expect(within(osm).getByText("every 7 days")).toBeInTheDocument();
  expect(within(osm).getByText("✓ Synced")).toBeInTheDocument();
  expect(within(table).getByText("! Last sync failed: timeout")).toBeInTheDocument();
  expect(within(table).getByText("Not loaded")).toBeInTheDocument();
  expect(screen.getByTestId("versions")).toHaveTextContent("2026-12-07 · kept for 2 saved scenarios");
  expect(await screen.findByTestId("station-differences")).toHaveTextContent("Only in OSM: Fire · PBS Letishte");
});

test("settings: base crews answer at once, go back to the list value, and roll back on failure", async () => {
  const calls: [string, number | null][] = [];
  let fail = false;
  const save = async (id: string, n: number | null) => {
    calls.push([id, n]);
    if (fail) throw new Error("x");
    const s = info.stations.find((x) => x.id === id)!;
    return { ...s, crews_total: n ?? s.crews_list };
  };
  render(<SettingsScreen load={async () => info} save={save} />);
  const amb = await screen.findByLabelText("Crews at Stochna gara");
  await act(async () => { fireEvent.change(amb, { target: { value: "4" } }); });
  expect(amb).toHaveValue(4);
  expect(within(amb.closest("tr")!).getByText("(list: 2)")).toBeInTheDocument();
  await act(async () => { fireEvent.change(amb, { target: { value: "2" } }); });
  expect(calls).toEqual([["a01", 4], ["a01", null]]);       // equal to the list → back to the list
  fail = true;
  await act(async () => { fireEvent.change(amb, { target: { value: "5" } }); });
  expect(amb).toHaveValue(2);
  expect(screen.getByRole("alert")).toHaveTextContent("The crews at Stochna gara were not saved");
});

test("settings: the language switch changes and keeps the language", async () => {
  render(<SettingsScreen load={async () => info} save={async () => info.stations[0]} />);
  fireEvent.click(screen.getByRole("radio", { name: "Български" }));
  await waitFor(() => expect(i18n.language).toBe("bg"));
  expect(localStorage.getItem("sct.lang")).toBe("bg");
  expect(document.documentElement.lang).toBe("bg");
  fireEvent.click(screen.getByRole("radio", { name: "English" }));
  await waitFor(() => expect(i18n.language).toBe("en"));
});
