# core/view/style — Visual style

## Dependencies
- none

## Input
- None.

## Output
- The fonts, colours, surfaces and motif used by every screen and by the exports.

## Rules
1. **Look**: generic and professional. Flat surfaces, thin borders, small corner radius. No glow, gradients, shadows for depth or other lighting effects. Not colourful or saturated: the UI stays grey so the data on the map stands out.
2. **Theme**: light.
3. **Grouping**
   - No cards, pills, coloured side borders or status dots.
   - Related items are one box split by thin lines (a list is one box with a line between rows, never a stack of boxes).
   - Panels are split by space and thin full-width lines. Section titles are small, muted, upper case.
   - Results read like a printed report: aligned columns, tabular numbers.
4. **Colour means something**: the accent is the primary action and the selected item; ok, warning and error colours are for states only. Everything else is grey.
5. **Glyphs**: simple line glyphs drawn as SVG, never an icon font or bitmap. A glyph-only button has an accessible name.
6. **Fonts**
   - Inter for all text. Numbers in KPIs and tables use tabular figures.
   - JetBrains Mono only for IDs and data versions.
7. **Colours** (warm stone + indigo)

   | Role | Colour |
   |---|---|
   | Background | `#FAF9F7` |
   | Surface (panels, cards) | `#FFFFFF` |
   | Border | `#E6E2DC` |
   | Muted text | `#6B655C` |
   | Text | `#24211D` |
   | Accent | `#4A55A2` |
   | Accent light (selected) | `#E3E5F4` |
   | Status ok | `#2F7A4F` |
   | Status warning | `#A86B0C` |
   | Status error | `#A8322D` |
   | Border of boxes on the map | `#CFCAC1` |

8. **Map colours**
   - Time on the map: core/view/time-scale.
   - Base map and 3D: core/view/map.
   - Population: 10 steps, the linear sRGB mix from `#FBEEDD` (cream) through `#F0A060` (orange, middle) to `#8A4A1C` (brown); step `k` (0–9) takes the mix at `k/9`.
   - Routes: ambulance `#4A55A2`, fire `#C4502A`.
   - Compare (difference between two scenarios): a diverging scale from `#5E3C99` (faster) through light grey `#F2F2F2` (no change) to `#E66101` (slower).
     Reading (P6-11): streets show A − B; within ±10 s counts as no change (starting value: below what a driver notices), and the scale is full at ±5 min (starting value: one closed street rarely moves a time more), mixed in sRGB from a quarter of the way at the edge of "no change". A street in only one of the two keeps the neutral street colour. Points that entered the white spots are orange, points that left them purple, sized by people.
9. **Motif: isochrone rings**. Thin concentric outlines, used sparingly: the logo, empty states, section headers and incidents on the map.

## Examples
- A primary button: accent fill, white text. A secondary button: surface fill, border, text colour.
- An empty Results screen shows the ring motif and the one action that fills it, with no text explaining it.

## Out of scope
- Layout of the screens (core/view/layout).

## Open questions
- 
