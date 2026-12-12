import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { ApiError } from "../api/client";
import type { scenariosApi } from "../api/scenarios";
import { changeCount, dayKind, emptyScenario, fromSaved, rows, sofiaHour, timeText, type SavedScenario } from "./model";
import { ScenarioProvider, useScenario } from "./ScenarioContext";
import { StationsProvider, useStations } from "./StationsContext";
import { FocusProvider, useFocus } from "../map/FocusContext";
import { WorksProvider } from "./WorksContext";
import { IncidentsProvider } from "./IncidentsContext";
import { ScenarioPicker } from "./ScenarioPicker";
import { ScenarioSection } from "./ScenarioSection";

test("an empty scenario is valid: now, live weather, no changes", () => {
  const s = emptyScenario(new Date("2026-12-15T06:30:00Z"));
  expect(s.time).toBe("2026-12-15T08:00");                    // Sofia is UTC+2 in winter
  expect(s.weather).toBe("live");
  expect(changeCount(s)).toBe(0);
  expect(rows(s).map((r) => r.kind)).toEqual(["time", "weather"]);
});

test("rule 1: day type; holiday flag wins", () => {
  const s = { ...emptyScenario(), time: "2026-12-19T12:00" };  // Saturday
  expect(dayKind(s)).toBe("weekend");
  expect(dayKind({ ...s, time: "2026-12-15T12:00" })).toBe("workday");
  expect(dayKind({ ...s, holiday: true })).toBe("holiday");
  expect(timeText({ ...s, time: "2026-12-15T08:00" }, "en")).toBe("Tue 15 Dec 2026, 08:00");
});

test("rows: time, weather, then every change; saved time keeps the Sofia hour", () => {
  const s = fromSaved({ ...emptyScenario(), time: "2027-01-15T08:00:00+02:00", weather: "snow",
    works: [{ segment: 12, state: "full", direction: "both" }],
    incidents: [{ location: [23.3, 42.7], ambulance: 0, fire: 2 }] });
  expect(s.time).toBe("2027-01-15T08:00");
  expect(rows(s).map((r) => r.kind)).toEqual(["time", "weather", "works", "incident"]);
  expect(changeCount(s)).toBe(2);
  expect(sofiaHour(new Date("2026-07-01T21:59:00Z"))).toBe("2026-07-02T00:00");   // summer UTC+3
});

function fakeApi(fail = false) {
  const store: SavedScenario[] = [];
  const api: typeof scenariosApi = {
    list: async () => [...store].reverse(),
    get: async (id) => store.find((s) => s.id === id)!,
    save: async (name, scenario) => {
      if (fail) throw new ApiError(503, { code: "network", message_key: "error.network", params: {} });
      const s = { id: `s${store.length + 1}`, name, data_version: "2026-12-11", is_reference: false,
        created_at: "2026-12-11T20:00:00+00:00", scenario: { ...scenario, time: scenario.time + ":00+02:00" } };
      store.push(s);
      return s;
    },
    remove: async () => {},
  };
  return { api, store };
}

const stationList = async () => ({ stations: [
  { id: "a1", service: "ambulance" as const, name: "Center", location: [23.32, 42.69] as [number, number], crews_total: 3 }] });

function Ui({ api }: { api: typeof scenariosApi }) {
  return <ScenarioProvider api={api}><StationsProvider load={stationList}><WorksProvider><IncidentsProvider><ScenarioSection /><ScenarioPicker api={api} /></IncidentsProvider></WorksProvider></StationsProvider></ScenarioProvider>;
}

test("edit weather and time, undo and redo, save, open again from the picker", async () => {
  const { api, store } = fakeApi();
  render(<Ui api={api} />);
  const list = screen.getByTestId("scenario-list");
  fireEvent.click(within(list).getByRole("button", { name: /Live weather/ }));
  fireEvent.click(screen.getByRole("radio", { name: "Snow" }));
  expect(within(list).getByRole("button", { name: /Snow/ })).toBeInTheDocument();
  fireEvent.click(within(list).getAllByRole("button")[0]);              // time row
  fireEvent.change(screen.getByLabelText("Hour"), { target: { value: "08" } });
  fireEvent.click(screen.getByLabelText("Public holiday"));
  expect(within(list).getByText("holiday")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Undo/ }));
  expect(within(list).queryByText("holiday")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: /Redo/ }));
  expect(within(list).getByText("holiday")).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText("Scenario name"), { target: { value: "Morning, snow" } });
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Save" })); });
  expect(store[0].name).toBe("Morning, snow");
  expect(store[0].scenario.weather).toBe("snow");
  expect(store[0].scenario.holiday).toBe(true);
  expect(screen.getByText(/Saved/)).toBeInTheDocument();

  // a new scenario, then open the saved one from the picker
  fireEvent.click(screen.getByRole("button", { name: /Scenario/, expanded: false }));
  await waitFor(() => screen.getByRole("option", { name: /Morning, snow/ }));
  fireEvent.click(screen.getByRole("button", { name: /New scenario/ }));
  expect(within(list).getByRole("button", { name: /Live weather/ })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Scenario/, expanded: false }));
  fireEvent.click(await screen.findByRole("button", { name: /Morning, snow/ }));
  expect(within(screen.getByTestId("scenario-list")).getByRole("button", { name: /Snow/ })).toBeInTheDocument();
  expect(screen.getByLabelText("Scenario name")).toHaveValue("Morning, snow");
  expect(screen.getByRole("button", { name: /Undo/ })).toBeDisabled();   // opening is not an edit
});

test("a failed save says so where it happened and keeps the edits", async () => {
  const { api } = fakeApi(true);
  render(<Ui api={api} />);
  fireEvent.click(within(screen.getByTestId("scenario-list")).getByRole("button", { name: /Live weather/ }));
  fireEvent.click(screen.getByRole("radio", { name: "Fog" }));
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Save" })); });
  expect(screen.getByRole("alert")).toHaveTextContent("server cannot be reached");
  expect(screen.getByRole("radio", { name: "Fog" })).toBeChecked();
});

function StationProbe() {
  const { edit } = useScenario();
  const st = useStations();
  const { focus } = useFocus();
  return (
    <>
      <button onClick={() => edit({ stations: [{ action: "set_crews", id: "a1", crews: 5, busy: 2 }, { action: "add", service: "fire", location: [23.4, 42.6], crews: 2 }] })}>changes</button>
      <output data-testid="sel">{`${st.selected?.id ?? "-"}|${focus?.at.join(",") ?? "-"}`}</output>
    </>
  );
}

test("station changes are rows; clicking one selects the station and shows it on the map", async () => {
  const { api } = fakeApi();
  render(<ScenarioProvider api={api}><FocusProvider><StationsProvider load={stationList}><WorksProvider><IncidentsProvider><ScenarioSection /><StationProbe /></IncidentsProvider></WorksProvider></StationsProvider></FocusProvider></ScenarioProvider>);
  await screen.findByText("changes");
  await new Promise((r) => setTimeout(r, 10));
  fireEvent.click(screen.getByText("changes"));
  const list = screen.getByTestId("scenario-list");
  expect(within(list).getByText("Crews changed")).toBeInTheDocument();
  expect(within(list).getByText("Center · 5 crews, 2 busy")).toBeInTheDocument();
  expect(within(list).getByText("Fire · 2 crews")).toBeInTheDocument();
  expect(screen.getByTestId("change-count")).toHaveTextContent("2 changes");
  fireEvent.click(within(list).getByText("New station").closest("button")!);
  expect(screen.getByTestId("sel")).toHaveTextContent("new1|23.4,42.6");
  fireEvent.click(within(list).getByText("Crews changed").closest("button")!);
  expect(screen.getByTestId("sel")).toHaveTextContent("a1|23.32,42.69");
});
