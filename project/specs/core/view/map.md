# core/view/map — Base map and 3D view

## Dependencies
- core/view/style
- core/view/time-scale
- core/data/road-network
- core/data/buildings

## Input
- Streets with their times, buildings, trees and parks from OpenStreetMap.
- The zoom level.

## Output
- The map drawn under every map view.

## Rules
1. **Flat map** (city zoom)
   - Background `#E3E0D9`. Parks and grass `#D6DCC8`.
   - Every coloured street has a thin dark edge: `#24211D` at 38% opacity, slightly wider than the street, drawn under it.
   - Street width grows with road class (main roads widest).
   Readings (P5-03): before a result arrives, streets are `#F6F2EA` (the 3D top tone), because white means a white spot (core/view/time-scale rule 4). Flat building footprints show from zoom 13 in `#D4CDC1` with `#968E82` edges; `#E2DCD1` is too close to the background to be seen. Parks and grass are OSM `leisure=park|garden|playground`, `landuse=grass|meadow|forest|recreation_ground|village_green` and `natural=wood|grassland|scrub`. Tiles always name their data version, so a cached tile of an older version is never shown.
2. **3D view** (street zoom)
   - Past a set zoom, the map tilts and buildings rise as plain blocks.
   - Building height: the OSM `height` tag, else `building:levels` × a level height.
   - Faces are flat tones, never shaded by a light: top `#F6F2EA`, sides `#E2DCD1` and `#D4CDC1` (by facing), edges `#968E82`.
   - Trees from OSM tree points: a short trunk `#786955` with a round crown `#96AA78`, outline `#6E8058`.
   - Streets keep their time colours and edges.
   Starting values (P5-04): the map tilts to 50° from zoom 15 and lies flat again below it; a level is 3 m; a building with neither `height` nor levels gets 1.5 levels, as future-district/data uses for a missing floor count.
   Readings (P5-04): MapLibre extrudes blocks with no vertical gradient, and a weak fixed light sets the two side tones by facing; the top keeps `#F6F2EA`. MapLibre draws edges only at ground level, as `#968E82` footprint lines. A tree is a trunk block (0–2.2 m, radius 0.35 m) with a crown block on it (2.2–6.5 m, radius 2.4 m); the crown outline is not drawn. Trees are OSM `natural=tree` points and are served only at zoom 14 and above.
3. Stations and other placed things stay visible in both views.

## Examples
- Reference picture: `design/mockup-3d.png`.
- Zooming into the centre of Sofia: the street map tilts, buildings rise to their tagged heights, trees appear along boulevards.

## Out of scope
- The time colours (core/view/time-scale).

## Open questions
- Zoom level where the 3D view starts.
- Level height and the height of a building with no tags.
