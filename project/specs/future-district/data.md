# future-district/data — Adding parts of the city that do not exist yet

## Dependencies
- core/data/road-network
- core/data/buildings
- core/data/population
- core/logic/travel-time/snapping

## Input
- What the user adds: a preset, a single building, or a drawn road.
- Placement: location, rotation.
- In a scenario's `additions` list (scenarios/data), each item is one of:
  - `{kind: "preset", type, location: [lon, lat], rotation}`: `location` is the centre of the copied square; `rotation` in degrees clockwise, default 0.
  - `{kind: "building", location: [lon, lat], building_type, residents}`.
  - `{kind: "road", road_type, line: [[lon, lat], …]}`: at least 2 points; the road is two-way.

## Output
- Added road segments, nodes, buildings and population points, used by the scenario like real ones.
- For the map (reading, P6-09): the job `additions` returns the added roads once per street, the access roads of rule 9 marked `link`, every gate with its position and whether it connected, the buildings, and the notices of rules 11–12. The client draws each preset's square from its size (rule 2) and rotation (rule 7); rotation is set in steps of 15° (starting value: fine enough to line a square up with nearby streets, few clicks).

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
   2. Squares that match the type's criteria (below) are kept.
   3. Among them, the square closest to the median in residents and number of buildings is chosen.
   Criteria per type (estimates; project/research/parameters.md §8):

   Floor area = footprint × `building:levels`. Use type defaults when levels are missing: house 2, apartments 6, other 1–2. Floor-area shares by OSM `building`:
   - residential = apartments / residential / house / detached / semidetached_house / terrace / dormitory
   - office = office / commercial
   - industrial = industrial / warehouse / manufacture
   - retail = retail / supermarket

   Many Sofia buildings are `building=yes`. Require that tagged buildings cover at least 50% of the floor area in the square, or treat `yes` as residential only inside residential land use.

   | # | type | residents/km² | floor-area shares | height (median levels) | other |
   |---|---|---|---|---|---|
   | 1 | block_district (L) | ≥ 10,000 | residential ≥ 70% | ≥ 8 | ≥ 30 apartment buildings |
   | 2 | block_quarter (M) | ≥ 12,000 | residential ≥ 75% | ≥ 8 | — |
   | 3 | new_complex (M) | 4,000–12,000 | residential ≥ 75% | 4–8 | ≤ 2 gates (few access roads); most buildings post-2000 if `start_date` exists |
   | 4 | house_district (L) | 1,000–4,000 | residential ≥ 80%, mostly house types | ≤ 3 | — |
   | 5 | house_street (S) | 1,000–5,000 | house types ≥ 80% | ≤ 3 | 5–30 buildings |
   | 6 | village_core (M) | 300–2,000 | residential ≥ 70% | ≤ 3 | outside the compact city (urban-cluster, not urban-centre, density) |
   | 7 | business_park (L) | ≤ 1,000 | office ≥ 60% | ≥ 4 | high ENACT `day_ratio` (≥ 3) |
   | 8 | industrial_zone (M) | ≤ 300 | industrial ≥ 60% | ≤ 3 | — |
   | 9 | mixed_centre (M) | ≥ 8,000 | residential 40–80%, retail + office ≥ 20% | ≥ 4 | inside the urban centre |
   | 10 | single_block (S) | — | 1–2 apartment buildings | ≥ 8 | ≥ 1 access street |
   | 11 | road_grid (L) | — | 0 (buildings dropped when copied) | — | drivable road density ≥ 15 km/km², taken from a type-1-like square |
   | 12 | park (M) | ≤ 100 | building footprint ≤ 5% of area | — | ≥ 70% `leisure=park` / green land use; roads only on edges |

   Starting values and readings (P2-06):
   - Squares are a grid aligned to multiples of the size in EPSG:32634; a square is scanned when its centre is inside Sofia Municipality.
   - Missing levels for "other" types: 1.5, the middle of 1–2 (starting value).
   - "Mostly house types" (`house_district`): house types ≥ 50% of the tagged floor area (starting value).
   - Floor-area shares are taken over the tagged floor area; the square must have ≥ `tagged_floor_area_min` of its floor area tagged.
   - Q7: `building=yes` inside OSM `landuse=residential` counts as residential: an apartment building when its footprint is ≥ `apartment_footprint_min` = 300 m² (starting value: Sofia houses are about 80–150 m², panel blocks over 600 m²), else a house.
   - Q7: a square's height is the median `building:levels` of its buildings that have the tag, when at least `levels_tagged_min` = 3 have it (starting value); otherwise the median with type defaults.
   - Apartment buildings: `building` = `apartments` or `residential`.
   - Urban centre / cluster: DEGURBA on a 1 km grid of the population points. Centre: 4-connected cells ≥ 1,500 inh/km² with ≥ 50,000 in all; cluster: 8-connected cells ≥ 300 inh/km² with ≥ 5,000 (starting values from the DEGURBA definition, research §8). A square takes the class of the 1 km cell its centre is in.
   - `day_ratio` of a square: day people ÷ residents, with the year's mean ratio of each point.
   - "Most buildings post-2000": more than half of the buildings that have a `start_date` start after 2000; passes when none has one.
   - Gates for `new_complex` are counted as in rule 6.
   - `single_block`: ≥ 1 access street = some street inside or on the edge of the square.
   - `road_grid`: a square that meets the `block_district` criteria without geometry and has ≥ 15 km/km² of streets (each two-way street counted once); its buildings and population points are dropped.
   - `park`: green = the parks, forests, wood, water and protected areas of candidate-sites/data; "roads only on edges" = streets inside the square, none deeper than `park_edge_band` = 50 m from its edge (starting value: one street width plus a pavement).
   - Q7, **unique presets**: the presets serve different purposes, so no two share any part of a square. First each type, in table order, takes its best square that meets all its criteria and is still free.
   - Q7, **fallback**: a type with no such square takes the free square that meets the most of its criteria (ties by rule 3.3, among the 400 squares meeting the most criteria without geometry); among such types, the one whose square meets the largest share of its criteria chooses first. Such a preset is marked `approximate` in the data; the user is not shown it, as it means nothing to them.
   - Closest to the median: smallest sum of |residents − median| ÷ median and |buildings − median| ÷ median, over the matching squares.
4. Each preset records its residents, number of buildings and area in m², shown to the user.
5. Population points of a preset keep their residents and the `day_ratio` of their original location.
6. Each preset has **gates**: points where its roads cross the edge of the copied area. A road crossing the edge is cut there and keeps the share of its length that is inside; a node exactly on the edge with a road leaving is itself a gate.

### Placing
7. The user places a preset by location and rotation. Everything in it moves and rotates together.
8. A preset goes only on open ground: the footprints of real buildings whose points lie in its square may cover at most `district_built_limit` of it (starting value 5 %: the centre is 30–40 % built, estates and house quarters 10–18 %, fields under 1 %). A refused place tells the user the built share and the limit, and nothing is added. Real roads under a placed preset stay; the preset is added on top.

   Readings: the check is `POST /api/v1/district-space` with the square's ring; if it cannot be made, the place is taken. Once a layout is chosen, the District task keeps placing it with its rotation until another is chosen; the action shows its name and the picker marks it.

   **Several in a row** (F2): placing never waits for the one before. Every click on open ground shows its square at once and queues it; the room checks run side by side and the districts join the scenario in the order of the clicks, each as its own undo step. A refused one drops out and the others stay. A placed district is not opened by placing it. A click on a placed square opens it, also while a layout is chosen; a click on open ground with one open places the next. A click inside a square still in the queue does nothing, so a double click places one.

   **Working out the connections** (F2): one `additions` job runs at a time. When it ends its result is drawn, and if the list has changed since, the next job takes the newest list, skipping those between. Districts that did not change stay drawn meanwhile.

The map stays where it is on placement, so the next click lands where the user aims (F2). The preset stores centres, areas and levels. Draw a schematic square of equivalent area at each centre, rotated with the layout, with 3 m per level in 3D. Missing attributes fall back to 100 m² and 1.5 levels. These display defaults do not change population or routing.

### Connecting
9. Each gate is joined to the nearest point on a road segment (real or added earlier in the scenario) within `gate_radius` (parameter, default 200 m) by a new two-way segment of type `residential`.
10. That segment is split at that point; the new node has `node_type = intersection`. Both directions of a two-way street are split at the same point. A point within 1 m of a segment's end uses the end node instead. Works on a split street apply to all its pieces.
11. A gate with no road within `gate_radius` stays unconnected, and the user is told (notice `gate_unconnected`, with the addition and gate number).
12. If no gate is connected, the preset is unreachable, and the user is told (notice `addition_unreachable`).

Show the count of unconnected gates out of the total for that addition. Expand for individual notices. While placing, the same count for the last placed district stands in the placing box and opens that district.

Gates and access roads are drawn for the open district only (F1): a large preset has up to 70 gates, and several districts bury the map under them. The others show their square, streets and buildings, with thinner lines when zoomed out. A site with few streets can miss many gates. Keep the configured search radius and let the planner move or rotate the district.

### Single buildings and roads
13. A single building has a location, `building_type` and a number of residents typed by the user. It is snapped to streets like any building. Its residents get `day_ratio` 1.
14. A drawn road has a road type; its ends connect like gates (rules 9–11).

## Examples
- A Mladost preset with 4 gates placed in an empty field; 3 gates have a road within 200 m → 3 access roads; 1 gate reported unconnected.

## Out of scope
- Designing new areas by hand beyond single buildings and roads.
- Removing real buildings or roads.

## Open questions
- none
