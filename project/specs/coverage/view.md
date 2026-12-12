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
   Readings (P6-01): the first run starts from the results panel ("Run a scenario"); after that every scenario change runs again. A run is a `coverage` job. Its street times colour the street tiles by segment id; switching the service or the limit recolours them without a new job. While a new result computes, the old colours fade to 35% opacity (usability rule 2).

## Examples
- Limit 8 min: a street at 5 min is in colour, a street at 12 min is dark grey, a street at 39 min is almost white.

## Out of scope
- The colour scale itself (core/view/time-scale).

## Open questions
- Areas view resolution (how fine the surface is drawn).
