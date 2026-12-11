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

test("full screen keeps only the map, its controls and the restore button", () => {
  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Full screen" }));
  expect(screen.queryByTestId("left-panel")).toBeNull();
  expect(screen.queryByTestId("results-panel")).toBeNull();
  expect(screen.queryByTestId("top-strip")).toBeNull();
  expect(screen.queryByTestId("action-bar")).toBeNull();
  expect(screen.getByTestId("map-controls")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Show panels" }));
  expect(screen.getByTestId("left-panel")).toBeInTheDocument();
});
