# core/view/style — Visual style

## Input
- Shared interface tokens from `client/src/style/tokens.ts` and map paint from `client/src/map/style.ts`.

## Output
- A light desktop workspace with a readable map and aligned results.

## Rules
1. Use cool grey surfaces, thin borders, 4–8 px corners and restrained shadows for floating controls. Keep the map visible between tools.
2. Use panels and dark text in the theme's surface colours (rule 9). Use a visible blue focus outline and pair colour with text or a recognizable symbol.
3. Group related rows with fine separators. Show the current task and its next step together. Give results aligned columns and tabular numbers.
4. Reserve the blue accent for actions and selection. Describe warnings, errors and completion in words.
5. Use SVG line glyphs with accessible names on icon-only controls.
6. Use Inter for interface text and JetBrains Mono for identifiers and data versions.
7. Use these interface colours. Test foreground text and service symbols against white at 4.5:1 or better.

   | Role | Colour |
   |---|---|
   | Background / surface | `#F5F8FB` / `#FFFFFF` |
   | Border / floating border | `#D8E1EA` / `#B7C7D7` |
   | Text / secondary text | `#172B42` / `#506176` |
   | Action / selected background | `#234EA0` / `#DFEBFF` |
   | Success / warning / error | `#176344` / `#875400` / `#A42034` |

8. Use consistent map symbols and legends.
   - Ambulance stations use navy `#103A80` and fire stations use burnt orange `#AE350A`. Distinguish the services by glyph and label. Emphasize the selected service. Use violet `#6B28A2` for added stations and lilac blocks with violet edges for future districts.
   - Ambulance routes use `#234EA0` and fire routes use `#AE350A`. Keep a white casing around routes.
   - Population uses ten linear sRGB steps through `#E9F5FB`, `#7599DA` and `#482779`, sampled at k/9.
   - Follow core/view/map for terrain and core/view/time-scale for travel time. Check separation at the limit under simulated protanopia and deuteranopia, alongside the divider and words.
   - Compare shows A minus B. Differences within ±10 s are grey `#F2F2F2`. Mix towards purple `#5E3C99` for faster or orange `#E66101` for slower, beginning a quarter of the way along the ramp and reaching full strength at ±5 minutes. Streets present on one side only stay neutral. Size white-spot changes by people, orange for entering and purple for leaving, half transparent without an outline and smaller when zoomed out, so the streets stay readable under them.
9. Use thin concentric rings in the logo, empty states and incident symbols.

## Themes (P10-05)
9. The interface colours come from a theme. The current light theme is too white overall; P10-05 proposes two or three themes (for example tinted surfaces with a darker left panel, and a dark theme) that keep the map's colours readable and the 4.5:1 contrast of rule 7. The owner picks the default; if more than one is kept, Settings offers a choice.
