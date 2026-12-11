# core/logic/travel-time/snapping — Cell centre to the road network

## Dependencies
- core/data/road-network

## Input
- A point (cell centre or station location), EPSG:4326.

## Output
- Snapped position: segment id and `f` = share of the segment's length from its start (0–1).

## Rules
1. The point is snapped to the nearest point on the nearest segment.
2. Cells are represented by their centre.
3. Stations are snapped the same way, as start points.
4. Time to reach a snapped point on segment A→B = time to reach A + `f` × segment time. If the reverse segment B→A exists, take the smaller of that and time to reach B + (1 − `f`) × reverse segment time.
5. The distance from the point to the road is not counted in the time.
6. A cell is unreachable if neither the cell nor any of its 8 neighbouring cells contains a segment.

## Examples
- Segment A→B of 60 s, `f = 0.25`, A reached at 100 s, no reverse segment → 115 s.

## Out of scope
- Walking from the road to the building.

## Open questions
- none
