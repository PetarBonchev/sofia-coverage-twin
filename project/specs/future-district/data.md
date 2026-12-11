# future-district/data — Adding parts of the city that do not exist yet

## Dependencies
- core/data/road-network
- core/data/buildings
- core/data/population
- core/logic/travel-time/snapping

## Input
- What the user adds: a preset, a single building, or a drawn road.
- Placement: location, rotation.

## Output
- Added road segments, nodes, buildings and population points, used by the scenario like real ones.

## Rules
### Presets
1. A preset is a copy of a real area of Sofia: its road segments, nodes, buildings and population points.
2. There are about 10 presets of different size and type (see Open questions).
3. Population points of a preset keep their residents and the `day_ratio` of their original location.
4. Each preset has **gates**: points where its roads cross the edge of the copied area.

### Placing
5. The user places a preset by location and rotation. Everything in it moves and rotates together.
6. Real buildings and roads under a placed preset stay; the preset is added on top.

### Connecting
7. Each gate is joined to the nearest point on an existing road segment within `gate_radius` (parameter, default 200 m) by a new two-way segment of type `residential`.
8. The existing segment is split at that point; the new node has `node_type = intersection`.
9. A gate with no road within `gate_radius` stays unconnected, and the user is told.
10. If no gate is connected, the preset is unreachable, and the user is told.

### Single buildings and roads
11. A single building has a location, `building_type` and a number of residents typed by the user. It is snapped to streets like any building.
12. A drawn road has a road type; its ends connect like gates (rules 7–9).

## Examples
- A Mladost preset with 4 gates placed in an empty field; 3 gates have a road within 200 m → 3 access roads; 1 gate reported unconnected.

## Out of scope
- Designing new areas by hand beyond single buildings and roads.
- Removing real buildings or roads.

## Open questions
- Choose the ~10 source areas (e.g. a large block district, houses, one street of houses, a square with blocks, a park).
