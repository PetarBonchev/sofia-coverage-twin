import { render, screen } from "@testing-library/react";
import { GlyphButton, glyphs } from "./glyphs";
import { Rings } from "./Rings";

test("every glyph is an inline SVG hidden from screen readers", () => {
  for (const G of Object.values(glyphs)) {
    const { container, unmount } = render(<G />);
    const svg = container.querySelector("svg")!;
    expect(svg).not.toBeNull();
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    unmount();
  }
});

test("a glyph-only button has an accessible name (rule 5)", () => {
  render(<GlyphButton name="close" label="Close" />);
  expect(screen.getByRole("button", { name: "Close" })).toBeInTheDocument();
});

test("ring motif draws thin concentric circles", () => {
  const { container } = render(<Rings count={3} />);
  const circles = container.querySelectorAll("circle");
  expect(circles).toHaveLength(3);
  expect([...circles].every((c) => c.getAttribute("stroke-width") === "1")).toBe(true);
});
