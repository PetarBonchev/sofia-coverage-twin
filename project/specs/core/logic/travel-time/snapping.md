# core/logic/travel-time/snapping — Any point to the road network

## Dependencies
- core/data/road-network

## Input
- A point, EPSG:4326: a building centre, a station location or any point on the map.

## Output
- Snapped position: segment id, `f` = share of the segment's length from its start (0–1), and walking distance in metres.
- Or `unreachable`.

## Rules
1. The point is snapped to the nearest point on the nearest segment.
2. Walking distance = straight-line distance from the point to the snapped position.
3. If the walking distance is above `max_walk` (parameter, default 750 m), the point is `unreachable`.
4. Time to reach a snapped point on segment A→B = time to reach A + `f` × segment time. If the reverse segment B→A exists, take the smaller of that and time to reach B + (1 − `f`) × reverse segment time. The station is the one that gave the smaller time.
5. Walking time = walking distance at `walk_speed` (parameter, default 4.5 km/h: crews carry equipment; project/research/parameters.md §6), added to the time.
6. Stations are snapped the same way, as start points; their walking time is added at the start.

## Examples
- Segment A→B of 60 s, `f = 0.25`, A reached at 100 s, no reverse segment, point on the road → 115 s.
- Same, but point 100 m from the road → 115 s + 80 s walking = 195 s.
- Point 900 m from the nearest road → `unreachable`.

## Out of scope
- Walking routes (walking is a straight line).

## Open questions
- none
