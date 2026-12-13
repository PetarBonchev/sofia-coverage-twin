import { fireEvent, render, screen } from "@testing-library/react";
import App from "./App";

test("shows the app name and the three panels", () => {
  render(<App />);
  expect(screen.getByText("Sofia Coverage")).toBeInTheDocument();
  expect(screen.getByRole("navigation", { name: "Main navigation" })).toBeInTheDocument();
  expect(screen.getByTestId("results-panel")).toBeInTheDocument();
  expect(screen.getByTestId("map-controls")).toBeInTheDocument();
});

test("nav order follows layout rule 2", () => {
  render(<App />);
  const items = screen.getAllByRole("button").filter((b) => b.classList.contains("nav-item")).map((b) => b.textContent);
  expect(items).toEqual(["Map", "Results", "Scenarios", "Compare", "Data sources", "Settings"]);
});

test("full screen hides the side panels only; the map buttons have their own toggle", () => {
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Full screen" }));
  expect(screen.queryByTestId("left-panel")).toBeNull();
  expect(screen.queryByTestId("results-panel")).toBeNull();
  expect(screen.getByTestId("top-strip")).toBeInTheDocument();
  expect(screen.getByTestId("action-bar")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Hide map buttons" }));
  expect(screen.queryByTestId("top-strip")).toBeNull();
  expect(screen.queryByTestId("action-bar")).toBeNull();
  expect(screen.getByTestId("map-controls")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Show panels" }));
  expect(screen.getByTestId("left-panel")).toBeInTheDocument();
  expect(screen.queryByTestId("top-strip")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Show map buttons" }));
  expect(screen.getByTestId("top-strip")).toBeInTheDocument();
});

test("Areas and Routes say what they need before there is anything to draw", () => {
  render(<App />);
  expect(screen.queryByTestId("view-hint")).toBeNull();
  const choose = (name: string) => {
    fireEvent.click(screen.getByRole("button", { name: /^View: / }));
    fireEvent.click(screen.getByRole("option", { name: new RegExp(name) }).querySelector("button")!);
  };
  choose("Areas");
  expect(screen.getByTestId("view-hint")).toHaveTextContent("Run a scenario to view areas");
  choose("Routes");
  expect(screen.getByTestId("view-hint")).toHaveTextContent("Place an incident in the Incidents task to view routes");
  choose("Streets");
  expect(screen.queryByTestId("view-hint")).toBeNull();
});
