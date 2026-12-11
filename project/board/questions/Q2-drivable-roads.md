---
id: Q2
status: answered
blocks: 
asked: 2026-12-11
answer: Keep the drivable list as built (now core/data/road-network rule 6). A signalled crossing gets its own node type `signal_crossing` with a small emergency delay of 2 s: people usually do not cross when they hear sirens. Spec updated; adjust the loader and its tests.
---
core/data/road-network says "drivable roads" but does not list the OSM `highway` values, and rule 5 does not say what a signalled pedestrian crossing (`highway=crossing` + `crossing=traffic_signals`) is. P1-02 went ahead with:

- drivable: `motorway, trunk, primary, secondary, tertiary` and their `_link`s, `unclassified, residential, living_street, service, road`; left out when `access=no/private` unless `emergency=yes`. Not drivable: `track`, `pedestrian`, `footway`, `path`, `cycleway`.
- a signalled crossing is not `crossing`; it becomes `intersection` or `none` by its number of arms.

Options:
1. Keep both as built and write them into the spec.
2. Add `track` and `pedestrian` (emergency vehicles can use them).
3. Treat a signalled crossing as `traffic_signals` (5 s delay instead of 0–2 s).

Recommendation: 1 plus 3: signalled crossings stop traffic like signals do.
