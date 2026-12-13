// The tab a collapsed side panel leaves on its screen edge (core/view/layout rule 2): an L-shaped key, like an
// Enter key turned over, with a bold chevron in its wide head. The head sits at the height of the panel's own
// collapse button, so the way back is where the way out was.
import { Glyph } from "../style/glyphs";

const SHAPE = "M0 1 H26 A8 8 0 0 1 34 9 V33 A7 7 0 0 1 27 40 H25 A5 5 0 0 0 20 45 V58 A7 7 0 0 1 13 65 H0";

export function EdgeTab({ side, label, onClick }: { side: "left" | "right"; label: string; onClick?: () => void }) {
  return (
    <button type="button" className={`edge-tab edge-tab-${side}`} aria-label={label} title={label} onClick={onClick}>
      <svg className="edge-tab-shape" width="35" height="66" viewBox="0 0 35 66" aria-hidden="true">
        <path d={SHAPE} />
      </svg>
      <span className="edge-tab-arrow"><Glyph name={side === "left" ? "chevronRight" : "chevronLeft"} size={20} /></span>
    </button>
  );
}
