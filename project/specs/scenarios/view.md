# scenarios/view — Scenario editing and incident routes

## Dependencies
- core/logic/dispatch
- core/view/style

## Input
- Dispatch result for each incident.

## Output
- Routes from stations to each incident on the map.

## Rules
1. Every station that sends crews has its route drawn, labelled with the number of crews and the arrival time.
2. The user can turn on the routes from all other reachable stations; they are drawn faded, labelled with their arrival time.
3. Routes use the route colours of their service (core/view/style), with a thin white edge.
4. The incident is drawn with the ring motif.
   Readings (P6-08): routes are a map view of their own ("Routes" in the View dropdown) showing both services; in it the View list has no Service section and the top-right box holds the "All stations" switch and the legend of the two route colours, plus a line when crews are missing. The dispatch job returns each route also as a line. A route's label sits 40% along it for ambulance and 60% for fire, so routes sharing streets stay readable; times use the map format (`7 min`). Incidents are placed like stations: in the Incident task adding is always on, the crews needed per service sit in the action bar (1 ambulance to start) and are kept between placements, and each map click adds an incident. Clicking an incident opens it to change its crews, move or go; while it is open, a map click only closes it. `MAX_NEED` (starting value 20 crews per service: well above what any station has) caps the crews one incident asks for. In every view other than Streets the streets are drawn neutral.

5. Choose the active task in the left panel. Explore edits time and weather. Stations, Works, District, Incident and Recommend each expose their own map actions. Switching tasks preserves the scenario and cancels placement. Follow core/view/layout for the visible controls and core/view/usability for immediate feedback.
6. In the Stations task adding is always on: the action bar holds Ambulance, Fire station and the crews of the next station (2 by default), kept between placements; a map click adds that station and adding goes on. Clicking a station opens it for crews, move and remove; while it is open, a map click only closes it. Click a station to inspect its service, crew availability and coverage. Edit crews focuses the input. Move station takes the next click. During ordinary inspection, the place popup summarizes local changes. Close it before choosing the next place.
7. On district placement show the square with a loading marker at once and leave the map where it is. Draw its buildings and roads, and its gates and access roads while it is open (future-district/data). Summarize missing connections in one line and expand for gate numbers and the search radius.

## Examples
- A sends 2 fire crews (240 s), B sends 1 (400 s) → two highlighted routes A → incident and B → incident. With "all stations" on, station C (520 s) is shown faded.

## Out of scope
- The colour values (core/view/style).

## Open questions
- none
