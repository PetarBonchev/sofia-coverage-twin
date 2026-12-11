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
2. There is one preset per type. Each type adds something the others do not.

| # | Type | Size | Content |
|---|---|---|---|
| 1 | `block_district` | L (1 km × 1 km) | many panel blocks, high density, many streets |
| 2 | `block_quarter` | M (500 m × 500 m) | panel blocks, high density |
| 3 | `new_complex` | M | modern mid-rise residential, few access roads |
| 4 | `house_district` | L | houses, low density, long streets |
| 5 | `house_street` | S (200 m × 200 m) | one street with houses |
| 6 | `village_core` | M | edge-of-city village, sparse roads |
| 7 | `business_park` | L | offices, few residents, many people by day |
| 8 | `industrial_zone` | M | warehouses, almost no residents |
| 9 | `mixed_centre` | M | flats and shops, dense streets |
| 10 | `single_block` | S | one or two blocks with an access street |
| 11 | `road_grid` | L | roads only, no buildings; a base to attach other presets to |
| 12 | `park` | M | green area with roads only at its edges |

3. Choosing the real area for a type:
   1. Sofia is scanned in squares of the type's size.
   2. Squares that match the type's criteria are kept (see Open questions).
   3. Among them, the square closest to the median in residents and number of buildings is chosen.
4. Each preset records its residents, number of buildings and area in m², shown to the user.
5. Population points of a preset keep their residents and the `day_ratio` of their original location.
6. Each preset has **gates**: points where its roads cross the edge of the copied area.

### Placing
7. The user places a preset by location and rotation. Everything in it moves and rotates together.
8. Real buildings and roads under a placed preset stay; the preset is added on top.

### Connecting
9. Each gate is joined to the nearest point on a road segment (real or added earlier in the scenario) within `gate_radius` (parameter, default 200 m) by a new two-way segment of type `residential`.
10. That segment is split at that point; the new node has `node_type = intersection`.
11. A gate with no road within `gate_radius` stays unconnected, and the user is told.
12. If no gate is connected, the preset is unreachable, and the user is told.

### Single buildings and roads
13. A single building has a location, `building_type` and a number of residents typed by the user. It is snapped to streets like any building.
14. A drawn road has a road type; its ends connect like gates (rules 9–11).

## Examples
- A Mladost preset with 4 gates placed in an empty field; 3 gates have a road within 200 m → 3 access roads; 1 gate reported unconnected.

## Out of scope
- Designing new areas by hand beyond single buildings and roads.
- Removing real buildings or roads.

## Open questions
- Criteria per type (residents per km², share of residential, office and industrial floor area, building height) for rule 3.
