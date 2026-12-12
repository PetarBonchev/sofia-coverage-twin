# core/view/layout — Screen layout and devices

## Dependencies
- core/view/style

## Input
- None. This spec sets the frame every screen lives in.

## Output
- The app shell: left panel, map area, results panel and the bars on the map.

## Rules
1. **Devices**
   - Desktop browser is the target, from 1366×768 up to 4K.
   - Tablet: view only (map and results), no editing.
   - Phone: a notice asks for a larger screen.
2. **Left panel**, top to bottom:
   - App name with the ring motif.
   - Navigation: Map, Results, Scenarios, Compare, Data sources, Settings. The language switch is in Settings.
   - **This scenario**: the scenario name, the number of changes, and one list with a row per part of the scenario: time, weather, then every change (station, crews, works, district, incident) with a short detail line. Clicking the time or weather row opens its editor; clicking a change shows it on the map. Under the list: undo, redo, save.
   - **Data**: one row per data group with its age (e.g. "Roads 9 days old"). The age is in the warning colour when it is past the source's sync interval.
   - The panel collapses to an icon strip.
3. **Centre: map**. The map is the main view and takes all space the panels leave.
4. **Top strip on the map**
   - Left: a **View** dropdown and a **Service** dropdown. Each shows its label and the current value with a ▾. The open list has a glyph and name per item and marks the selected one; the list can grow.
   - Right: the limit and the time scale (core/view/time-scale) in one box.
   - Each item is its own box, with a gap between them.
   - Time and weather are not repeated here (they are in the left panel).
   Readings (P5-05): the views are Streets, Areas and Population; routes can join later. Clicking the limit opens a minutes field, and a new limit is stored as the scenario's `limit_s` for the selected service, so it is an undoable change. The scale shows the 20 time-scale steps with a line at the limit and max at its end; each step's tooltip gives the minutes it reaches.
5. **Map controls**: one box split by thin lines, at the right under the top strip: zoom in, zoom out, north, locate, full screen.
6. **Bottom action bar on the map**
   - Separate buttons with a gap between them: station, crews, works, district, incident; then recommend (primary); then the scenario picker; then the button that hides the bar.
   - The scale bar sits at the bottom right, above the action bar.
7. **Right: results panel**
   - Header: "Results", an export icon and an expand icon. Export appears only there.
   - The headline KPI, the other KPIs, and the lowest districts.
   - Compare is one button at the bottom.
   - Expand opens a full Results screen with a layout made for the full width.
   Readings (P6-04): the panel shows the service chosen in the top strip: its headline KPI large, its other KPIs, people in white spots, then the lowest districts. Each value carries its difference from the baseline (kpis/logic rule 7), in the ok colour when better and the error colour when worse; a "Compared with" picker under the KPIs chooses the reference scenario (default Now). The lowest districts are the `LOWEST_COUNT` (starting value 5: fits the panel at 1366×768) with the lowest headline KPI; on a tie the longer average time comes first; districts with no people are left out. The full screen shows both services side by side and a table of every district. KPIs follow each finished coverage run and are greyed while a new one computes.
8. **Full-screen map**
   - Hides the left panel, results panel, top strip and action bar.
   - Only the map and its controls stay, plus one button that brings everything back.

## Examples
- Reference picture: `design/mockup-map.png` (the view list is shown open).
- A presenter hides everything: only the map, the map controls and the restore button are visible.
- A planner clicks "Works · Tsarigradsko shose" in the left panel: the map moves to the works.
- Roads synced weekly, last sync 9 days ago: "Roads 9 days old" in the warning colour.

## Out of scope
- What each panel and screen contains in detail (each feature's view spec).
- Colours, fonts and the motif (core/view/style).

## Open questions
- 
