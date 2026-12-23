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
2. **Left panel**. Keep the brand and navigation to Map, Results, Scenarios, Compare, Data sources and Settings. On Map, list every task under the heading "Actions", always visible, as rows like the navigation; the active one has a blue edge fading into the panel, and its one-line instruction below. Start in Explore. The scenario name, change count, undo, redo and save apply to the whole scenario. The panel collapses away, leaving a tab stuck to the screen edge that brings it back: an L-shaped key (an Enter key turned over) drawn like the other boxes, with the chevron in its wide head, the head level with the left panel's collapse button, the same height on both sides, so the way back is where the way out was. The map's own buttons move aside to make room for it. Side panels scroll with a thin scrollbar that shows only while the pointer is over them and does not grow under it.
3. **Map**. Fill the space between the panels. Keep placed features visible across tasks. Switching tasks cancels unfinished placement and clears the active editor while retaining completed changes.
4. **Task controls**. Show only the relevant tools in the map action bar. The left panel lists every change of the scenario in every task. Show data ages in Explore, warning when a source is past its sync interval.

   | Task | Left panel | Map tools |
   |---|---|---|
   | Explore | All changes | View, service, limit, legend and scenario picker |
   | Stations | All changes | Ambulance, Fire station and crews for the next station; a map click adds it, a station click edits it |
   | Works | All changes | Closure and direction buttons that move to their next value; a street click closes it, a second click opens it |
   | District | All changes | Choose and turn a layout; it stays chosen and each map click places it on open ground |
   | Incident | All changes | Crews needed for the next incident; a map click places it, an incident click edits it; switch between Streets and Routes |
   | Recommend | All changes | Choose a service and constraints, then run the search |

   **Putting the tool down** (F3): Stations, Works, District and Incident start with their tool in hand, and a map click uses it. A right click on the map, `Esc`, or the X at the end of the action bar puts it down: the mouse is normal again, nothing is chosen and a map click inspects the place, as in Explore. The task stays open. The same button, now a plus, takes the tool up again, as do choosing the task or any choice in the action bar. While something is being moved, a right click or `Esc` only cancels the move. Dragging with the right button still turns the map.
5. **View controls**. Show the top strip in Explore and Incident. Without it, the notes and legends (top left) and the map controls (top right) move up into its place, so nothing looks missing. Explore offers Streets, Areas, Population and Routes. There is one View dropdown: its button reads the view and its second choice ("Streets · Ambulance"); under the views, a Service section (Show in Population, none in Routes) holds that second choice. Mark the current view and service in their lists. The street outlines toggle sits at the bottom of the View list. On coverage maps edit the service limit in minutes and store the change in `limit_s`. Population and Routes have their own legend controls. A view with nothing to draw yet blurs the map under the map buttons and says in large centred text what it needs: Areas before the first coverage result ("Calculating coverage…" while it computes), Routes before an incident is placed. Works and Recommend open on Streets.
6. **Map controls**. Keep zoom, north, locate, full screen and scale available. Under full screen, one control hides and shows the map buttons (top strip, editors, legends and action bar); the map controls themselves always stay. Remember street outlines per view (core/view/map).
7. **Right: results panel**
   - Header: a collapse icon, "Results", an export icon and an expand icon. Export appears only there.
   - Like the left panel, it collapses to a small tab on the screen edge and reopens from there; the map takes the room.
   - The headline KPI, the other KPIs, and the lowest districts.
   - Compare is one button at the bottom.
   - Expand opens a full Results screen with a layout made for the full width.
   Readings (P6-04): the panel shows the service chosen in the top strip: its headline KPI large, its other KPIs, people in white spots, then the lowest districts. Each value carries its difference from the baseline (kpis/logic rule 7), in the ok colour when better and the error colour when worse; a "Compared with" picker under the KPIs chooses the reference scenario (default Now). The lowest districts are the `LOWEST_COUNT` (starting value 5: fits the panel at 1366×768) with the lowest headline KPI; on a tie the longer average time comes first; districts with no people are left out. The full screen shows both services side by side and a table of every district. KPIs follow each finished coverage run and are greyed while a new one computes.
8. **Full-screen map**
   - Hides the left panel and the results panel; the map buttons stay unless they are hidden with their own control (rule 6).
   - The full-screen control keeps its place among the map controls and brings the panels back.
   **Legends** (F1): all legends share one box at the top left, one line per layer, and name only what is on the map now (no "Partly closed" without such a street, no gates without an open district).
9. **Progress line.** The line that shows work in progress runs along the top edge of the loading notes box, from its left edge to its right edge, only while the box is shown; it never spans the map.
10. **Panel widths.** The left and right panels can be resized by dragging their inner edge (a thin handle that shows on hover, with a resize cursor), between a minimum and a maximum that keep their content readable. Double-clicking the handle restores the default width. Widths are remembered in the browser. The defaults are chosen so the two panels look balanced next to each other.

## Examples
- A planner chooses District, selects a preset and clicks the placement point. Switching to Works leaves the district on the map.
- A presenter turns on full screen and hides the map buttons: only the map and the map controls are visible. The same two controls bring everything back.
- A planner clicks "Works · Tsarigradsko shose" in the left panel: the map moves to the works.
- Roads synced weekly, last sync 9 days ago: "Roads 9 days old" in the warning colour.

## Out of scope
- What each panel and screen contains in detail (each feature's view spec).
- Colours, fonts and the motif (core/view/style).

## Open questions
- 
