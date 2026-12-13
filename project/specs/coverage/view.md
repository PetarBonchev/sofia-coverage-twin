# coverage/view — Coverage on the map

## Dependencies
- core/logic/routing
- core/logic/travel-time/snapping
- core/view/time-scale

## Input
- Routing result for the selected service (ambulance or fire).
- Time limit for the service (ambulance 8 or 15 min, fire 10 min; user can change it).

## Output
- Two map views of the same result; the user switches between them.

## Rules
1. **Streets view**: every street is coloured by its time.
2. **Areas view**: every point of the map is coloured by its time, using the snapping rule (nearest street time + walking).
3. Both views colour times with core/view/time-scale.
4. Run from Results or start automatically on the first edit. Follow later edits and undo. Use the fastest arrival from all available stations of the selected service, including when several stations are close together. Distinguish the other service with subdued symbols. A busy station with no available crew contributes no coverage.
5. Colour the streets by segment ID. Reuse the two services’ times when switching service or applying a different limit. Fade previous streets to 35% during recalculation. In Areas remove the superseded grid and disregard obsolete drawing callbacks.
6. Draw cells of `area_cell_m` (default 100 m) inside the city. Snap at each centre and add walking time. Beyond `max_walk` the cell is white. Keep neutral streets faint and outlines off by default. Remember outlines separately from Streets.
7. Click a point for the snapped arrival of each service. The cell centre can have a different arrival from the exact click. A station popup reports street nodes assigned to it within the limit. See core/view/map.

## Examples
At an eight-minute limit a five-minute street is blue and a twelve-minute street is amber. A nearby fire station alone cannot bring ambulance response inside the limit.

## Out of scope
- The colour scale itself (core/view/time-scale).
