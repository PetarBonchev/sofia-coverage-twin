// Line glyphs drawn as SVG (style rule 5). A glyph alone is decorative;
// a glyph-only button gets its accessible name from GlyphButton.
import type { ReactNode } from "react";

type P = { size?: number };

function Svg({ size = 16, children }: P & { children: ReactNode }) {
  return (
    <svg width={size} height={size} viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth={1.25}
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      {children}
    </svg>
  );
}

export const glyphs = {
  chevronLeft: (p: P) => <Svg {...p}><path d="M10 3 5 8l5 5" /></Svg>,
  chevronRight: (p: P) => <Svg {...p}><path d="m6 3 5 5-5 5" /></Svg>,
  chevronDown: (p: P) => <Svg {...p}><path d="m3 6 5 5 5-5" /></Svg>,
  close: (p: P) => <Svg {...p}><path d="m4 4 8 8M12 4l-8 8" /></Svg>,
  plus: (p: P) => <Svg {...p}><path d="M8 3v10M3 8h10" /></Svg>,
  minus: (p: P) => <Svg {...p}><path d="M3 8h10" /></Svg>,
  expand: (p: P) => <Svg {...p}><path d="M3 6V3h3M13 6V3h-3M3 10v3h3M13 10v3h-3" /></Svg>,
  collapse: (p: P) => <Svg {...p}><path d="M6 3v3H3M10 3v3h3M6 13v-3H3M10 13v-3h3" /></Svg>,
  undo: (p: P) => <Svg {...p}><path d="M5 4 2 7l3 3" /><path d="M2 7h8a4 4 0 0 1 0 8H7" /></Svg>,
  redo: (p: P) => <Svg {...p}><path d="m11 4 3 3-3 3" /><path d="M14 7H6a4 4 0 0 0 0 8h3" /></Svg>,
  station: (p: P) => <Svg {...p}><path d="M3 14V7l5-4 5 4v7z" /><path d="M8 8v4M6 10h4" /></Svg>,
  incident: (p: P) => <Svg {...p}><circle cx="8" cy="8" r="2" /><circle cx="8" cy="8" r="5" /></Svg>,
  works: (p: P) => <Svg {...p}><path d="M2 13h12M4 13l3-9h2l3 9M5 9h6" /></Svg>,
  district: (p: P) => <Svg {...p}><path d="M2 3h5v5H2zM9 3h5v5H9zM2 10h12v3H2z" /></Svg>,
  layers: (p: P) => <Svg {...p}><path d="m8 2 6 3-6 3-6-3z" /><path d="m2 8 6 3 6-3M2 11l6 3 6-3" /></Svg>,
  settings: (p: P) => <Svg {...p}><circle cx="8" cy="8" r="2" /><path d="M8 1.5v2M8 12.5v2M1.5 8h2M12.5 8h2M3.4 3.4l1.4 1.4M11.2 11.2l1.4 1.4M3.4 12.6l1.4-1.4M11.2 4.8l1.4-1.4" /></Svg>,
  download: (p: P) => <Svg {...p}><path d="M8 2v8M4.5 6.5 8 10l3.5-3.5M3 13h10" /></Svg>,
  compass: (p: P) => <Svg {...p}><path d="M8 2 10.5 9h-5z" /><path d="M5.5 9 8 14l2.5-5" /></Svg>,
  locate: (p: P) => <Svg {...p}><circle cx="8" cy="8" r="4" /><path d="M8 1.5v2.5M8 12v2.5M1.5 8H4M12 8h2.5" /></Svg>,
  clock: (p: P) => <Svg {...p}><circle cx="8" cy="8" r="6" /><path d="M8 4.5V8l2.5 1.5" /></Svg>,
  weather: (p: P) => <Svg {...p}><path d="M8 1.5v13M2.4 4.75l11.2 6.5M2.4 11.25l11.2-6.5" /></Svg>,
  search: (p: P) => <Svg {...p}><circle cx="7" cy="7" r="4" /><path d="m10 10 4 4" /></Svg>,
} as const;

export type GlyphName = keyof typeof glyphs;

export function Glyph({ name, size }: { name: GlyphName; size?: number }) {
  const G = glyphs[name];
  return <G size={size} />;
}

/** A button showing only a glyph; `label` is its accessible name (rule 5). */
export function GlyphButton({ name, label, onClick, pressed }: {
  name: GlyphName; label: string; onClick?: () => void; pressed?: boolean;
}) {
  return (
    <button type="button" className="btn btn-glyph" aria-label={label} title={label} onClick={onClick}
      aria-pressed={pressed}>
      <Glyph name={name} />
    </button>
  );
}
