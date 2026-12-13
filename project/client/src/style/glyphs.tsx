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
  pencil: (p: P) => <Svg {...p}><path d="M10.5 2.5l3 3L5.5 13.5H2.5v-3z" /><path d="m9 4 3 3" /></Svg>,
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
  streets: (p: P) => <Svg {...p}><path d="M2 13 6 3M14 13 10 3M8 4v2M8 8v2M8 12v1" /></Svg>,
  areas: (p: P) => <Svg {...p}><path d="M2 2h12v12H2z" /><path d="M2 8h12M8 2v12" /></Svg>,
  people: (p: P) => <Svg {...p}><circle cx="6" cy="5" r="2" /><path d="M2 13c0-2.5 1.8-4 4-4s4 1.5 4 4" /><circle cx="11.5" cy="5.5" r="1.5" /><path d="M11 9c1.8 0 3 1.2 3 3.5" /></Svg>,
  ambulance: (p: P) => <Svg {...p}><path d="M1.5 4.5h8v7h-8zM9.5 7h3l2 2.5v2h-5" /><circle cx="4.5" cy="12" r="1.2" /><circle cx="11.5" cy="12" r="1.2" /><path d="M5.5 6.5v3M4 8h3" /></Svg>,
  fire: (p: P) => <Svg {...p}><path d="M8 14c-2.8 0-4.5-1.8-4.5-4.2C3.5 7 6 5.6 6.5 2.5 9 4 12.5 6.5 12.5 9.8 12.5 12.2 10.8 14 8 14z" /><path d="M8 14c-1.1 0-1.9-.8-1.9-1.9 0-1.3 1.1-1.9 1.4-3.1 1.2.7 2.4 1.8 2.4 3.1 0 1.1-.8 1.9-1.9 1.9z" /></Svg>,
  routes: (p: P) => <Svg {...p}><circle cx="3.5" cy="12.5" r="1.5" /><circle cx="12.5" cy="3.5" r="1.5" /><path d="M5 12.5h3.5a2 2 0 0 0 0-4h-1a2 2 0 0 1 0-4H11" /></Svg>,
  eye: (p: P) => <Svg {...p}><path d="M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8z" /><circle cx="8" cy="8" r="2" /></Svg>,
  eyeOff: (p: P) => <Svg {...p}><path d="M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8z" /><circle cx="8" cy="8" r="2" /><path d="m2.5 2.5 11 11" /></Svg>,
  cube: (p: P) => <Svg {...p}><path d="M8 1.8 13.5 5v6L8 14.2 2.5 11V5z" /><path d="M2.5 5 8 8.2 13.5 5M8 8.2v6" /></Svg>,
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
