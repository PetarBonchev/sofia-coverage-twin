# coverage/view — Coverage on the map

## Dependencies
- core/logic/routing
- core/logic/travel-time/snapping

## Input
- Routing result for the selected service (ambulance or fire).
- Time limit for the service (ambulance 8 or 15 min, fire 10 min; user can change it).

## Output
- Two map views of the same result; the user switches between them.

## Rules
1. **Streets view**: every street is coloured by its time.
2. **Areas view**: every point of the map is coloured by its time, using the snapping rule (nearest street time + walking).
3. Both views use the same colour scale.
4. The colour fades to white as the time goes past the limit. White = white spot.
5. `unreachable` and `over_cutoff` are shown as full white.

## Examples
- Limit 8 min: a street at 5 min is fully coloured, a street at 12 min is almost white.

## Out of scope
- Exact colours (design system).

## Open questions
- Colour scale: how fast it fades after the limit.
- Areas view resolution (how fine the surface is drawn).
