import { render, screen } from "@testing-library/react";
import App from "./App";

test("shows the app name from its translation key", () => {
  render(<App />);
  expect(screen.getByRole("heading", { name: "Sofia Coverage Twin" })).toBeInTheDocument();
});
