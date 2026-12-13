// core/view/layout rule 4 and core/view/time-scale rules 6-7 in the top strip.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ScenarioProvider, useScenario } from "../scenario/ScenarioContext";
import { RunProvider } from "../run/RunContext";
import { MapViewProvider, useMapView } from "./MapViewContext";
import { PopulationProvider } from "./PopulationView";
import { TopStrip } from "./TopStrip";

const api = { list: async () => [], save: async () => { throw new Error("no"); }, get: async () => { throw new Error("no"); },
  update: async () => { throw new Error("no"); }, remove: async () => undefined } as never;

function Probe() {
  const v = useMapView();
  const s = useScenario();
  return <output data-testid="probe">{`${v.view}|${v.service}|${JSON.stringify(s.scenario.parameters)}|${s.canUndo}`}</output>;
}

function setup() {
  render(<ScenarioProvider api={api}><RunProvider><MapViewProvider><PopulationProvider><TopStrip /><Probe /></PopulationProvider></MapViewProvider></RunProvider></ScenarioProvider>);
  return () => screen.getByTestId("probe").textContent;
}

describe("top strip", () => {
  it("shows each dropdown's label and current value; the open list marks the selected item", () => {
    const probe = setup();
    const view = screen.getByRole("button", { name: "View: Streets · Ambulance" });
    expect(view).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(view);
    const list = screen.getByRole("listbox", { name: "View" });
    const opts = within(list).getAllByRole("option");
    expect(opts.map((o) => o.textContent?.replace("✓", "").trim())).toEqual(["Streets", "Areas", "Population", "Routes"]);
    expect(opts[0]).toHaveAttribute("aria-selected", "true");
    expect(opts[0].querySelector("svg")).not.toBeNull();                 // a glyph per item
    fireEvent.click(within(opts[1]).getByRole("button"));
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(screen.getByRole("button", { name: "View: Areas · Ambulance" })).toBeInTheDocument();
    expect(probe()).toMatch(/^areas\|ambulance/);
  });

  it("switches the service, and the limit follows the service", () => {
    const probe = setup();
    expect(screen.getByTestId("limit-box")).toHaveTextContent("8 min");
    fireEvent.click(screen.getByRole("button", { name: "View: Streets · Ambulance" }));   // the service sits in the View list
    fireEvent.click(within(screen.getByRole("listbox", { name: "Service" })).getByText("Fire"));
    expect(probe()).toMatch(/\|fire\|/);
    expect(screen.getByRole("button", { name: "View: Streets · Fire" })).toBeInTheDocument();
    expect(screen.getByTestId("limit-box")).toHaveTextContent("10 min");
  });

  it("Escape and a click outside close a list", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: "View: Streets · Ambulance" }));
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("listbox")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "View: Streets · Ambulance" }));
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("listbox")).toBeNull();
  });

  it("the scale shows 20 steps with a line at the limit and the max; changing the limit is an undoable edit", () => {
    const probe = setup();
    const steps = screen.getAllByTestId("scale-step");
    expect(steps).toHaveLength(20);
    expect(steps[9]).toHaveClass("at-limit");
    expect(steps[9]).toHaveAttribute("title", "up to 8 min");
    expect(steps[19]).toHaveAttribute("title", "up to 40 min");
    expect(screen.getByTestId("limit-box")).toHaveTextContent("40");
    const before = steps.map((s) => s.style.background);
    fireEvent.click(screen.getByRole("button", { name: "Change the time limit" }));
    fireEvent.change(screen.getByLabelText("Limit in minutes"), { target: { value: "15" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(screen.getByTestId("limit-box")).toHaveTextContent("15 min");
    expect(probe()).toContain('{"limit_s":{"ambulance":900}}|true');
    const after = screen.getAllByTestId("scale-step");
    expect(after[9]).toHaveAttribute("title", "up to 15 min");                 // steps recomputed
    expect(after.map((s) => s.style.background)).toEqual(before);              // colours stay
  });

  it("refuses a limit at or past max", () => {
    const probe = setup();
    fireEvent.click(screen.getByRole("button", { name: "Change the time limit" }));
    fireEvent.change(screen.getByLabelText("Limit in minutes"), { target: { value: "40" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(probe()).toContain("{}|false");
  });
});
