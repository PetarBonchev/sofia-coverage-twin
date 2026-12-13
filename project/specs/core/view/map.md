# core/view/map — Base map, buildings and inspection

## Dependencies
- core/view/style
- core/view/time-scale
- core/data/road-network
- core/data/buildings

## Input
- Versioned street, building, tree, water, park and district geometry, camera zoom and current scenario.

## Output
- A common map beneath the analysis layers, with one location or station popup.

## Rules
1. Draw water in `#8DC9ED` and green space in `#B9DDCB` against `#E9EFF3`. Show localized district names from zoom 11 to below 15 and footprints from zoom 13 in `#CAD5E1` with `#53677F` edges. Increase street width with importance. Streets start in `#F9FBFF`. Use the data version in tile URLs and change the style revision when the tile schema changes.
   - The street outlines toggle is a compact switch with a small street icon, styled like the other map buttons, not a bare checkbox (P10-03).
   - Street outlines use `#172B42` at 38% opacity. Default to on for Streets and off elsewhere. Remember each view independently in browser storage. Reduce neutral streets to 24% opacity on Areas and Population.
2. At zoom 15 and above, ease to 56° over 600 ms. Cap pitch at 60° and restore the target after a pitch gesture. Below 15 return to 0°. From zoom 15 a 3D switch pops up as its own button left of the map controls, under the top strip, and goes again below 15. It is on by default and remembered in the browser. Off, the map stays flat at every zoom: no tilt, no extruded buildings, roofs or trees, and flat building footprints instead; on again, 3D returns.
   - Use tagged height in metres, otherwise 3 m per level. Assume 1.5 levels when both tags are absent. Shade the extrusions with map-relative lighting and a vertical gradient. Draw the footprint edge and extrude a narrow dark rim at the roof. Raise the rim 0.18 m above the roof to keep it visible.
   - Show tree trunks and crowns from OSM tree points. Keep station and scenario symbols above the map.
   - Street tiles at zoom 12 and below carry simplified lines (one tile unit), no end nodes and no service roads (under a pixel there, 38 % of the segments); there a click in Works zooms to street level instead of picking. Street works layers exist only while there are works. The browser may keep a tile a day when its URL names the data version, 5 minutes otherwise; a tile schema change also changes the URL (`style=`).
   - Station symbols shrink as the map zooms out so the coverage under them stays readable: a plain dot below zoom 11.5, a small icon below 13, the full icon below 15 and a large one from 15, where they are there to be found and clicked (starting values). A chosen station is at least the full icon, and in the Stations task every station is, so they are easy to find.
3. A click outside placement tools opens one popup at the selected point. Show the district, both service times or their reachability, night and day population in the surrounding 100 m square and local changes. Include works on the clicked street, districts under the click and station edits or incidents within 75 m. The popup opens at its full size, with placeholders until the reply, on the side of the point where it fits, so it neither grows nor moves.
4. A station click shows service, crews, free crews and the number of street nodes assigned to it within the limit. Offer Edit crews and Move station. Keep the selection visible while inspection loads. Report errors in the popup and discard late replies after a change of selection.
5. Close with Escape, the close control or an outside click. A placement tool owns the next map click while active.

## Starting values
The 56° pitch and 60° cap keep roofs and sides visible together. The 600 ms transition helps track orientation. A 75 m radius includes the corners of a 100 m square with a small allowance for selection. District labels stop at zoom 15 to leave room for building detail.
