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
5. The straight-line distance from the point to the snapped position is added as walking time at `walk_speed` (parameter, default 5 km/h).
6. A cell is unreachable if neither the cell nor any of its 8 neighbouring cells contains a segment.

## Examples
- Segment A→B of 60 s, `f = 0.25`, A reached at 100 s, no reverse segment, cell centre on the road → 115 s.
- Same, but cell centre 100 m from the road → 115 s + 72 s walking = 187 s.

## Out of scope
- Walking routes (walking is a straight line).

## Open questions
- none
