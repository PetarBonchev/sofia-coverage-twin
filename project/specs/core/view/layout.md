# core/view/layout — Screen layout and devices

## Dependencies
- core/view/style

## Input
- None. This spec sets the frame every screen lives in.

## Output
- The app shell: navigation, map area, results panel and the bars around the map.

## Rules
1. **Devices**
   - Desktop browser is the target, from 1366×768 up to 4K.
   - Tablet: view only (map and results), no editing.
   - Phone: a notice asks for a larger screen.
2. **Left: navigation**
   - Shows the app name and the sections: Map, Results, Scenarios, Compare, Data sources, Settings, and the language switch.
   - Data sources shows each source with its sync status and data age.
   - Collapses to an icon strip.
3. **Centre: map**. The map is the main view and takes all space the panels leave.
4. **Top strip on the map**
   - Current time and weather of the scenario (e.g. "Tue 08:00 · snow"). Clicking opens the editor for them.
   - The view switcher: streets, areas, population, routes.
5. **Bottom action bar on the map**
   - Buttons that place things on the map or start an action: station, crew change, works, future district, incident, recommend.
   - A picker for scenarios and presets.
   - The bar can be hidden with its own button.
6. **Right: results panel**
   - Shows the KPIs of the current scenario.
   - One button expands it to a full Results screen with a layout made for the full width.
7. **Full-screen map**
   - Hides the navigation, results panel, top strip and action bar.
   - Only the map and its controls (zoom, rotate, locate) stay, plus one button that brings everything back.

## Examples
- A presenter hides everything: only the map, the map controls and the restore button are visible.
- A planner on a 1366×768 laptop collapses the navigation to icons to give the map more room.

## Out of scope
- What each panel and screen contains in detail (each feature's view spec).
- Colours, fonts and the motif (core/view/style).

## Open questions
- 
