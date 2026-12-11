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
3. **Fonts**
   - Inter for all text. Numbers in KPIs and tables use tabular figures.
   - JetBrains Mono only for IDs and data versions.
4. **Colours** (warm stone + indigo)

   | Role | Colour |
   |---|---|
   | Background | `#FAF9F7` |
   | Surface (panels, cards) | `#FFFFFF` |
   | Border | `#E6E2DC` |
   | Muted text | `#6B655C` |
   | Text | `#24211D` |
   | Accent | `#4A55A2` |
   | Accent light (selected, chips) | `#E3E5F4` |
   | Status ok | `#2F7A4F` |
   | Status warning | `#A86B0C` |
   | Status error | `#A8322D` |

5. **Map colours**
   - Time on the map: core/view/time-scale.
   - Compare (difference between two scenarios): a diverging scale from `#5E3C99` (faster) through light grey `#F2F2F2` (no change) to `#E66101` (slower).
6. **Motif: isochrone rings**. Thin concentric outlines, used sparingly: the logo, empty states and section headers.

## Examples
- A primary button: accent fill, white text. A secondary button: surface fill, border, text colour.
- An empty Results screen shows the ring motif and a short line telling the user to run a scenario.

## Out of scope
- Layout of the screens (core/view/layout).

## Open questions
- Colours for population on the map.
- Colours for routes of the two services.
