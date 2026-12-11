# core/view/time-scale — Colour scale for times on the map

## Dependencies
- core/logic/routing
- core/view/style

## Input
- A time in minutes, or `over_cutoff`, or `unreachable`.
- `limit`: the time limit of the service (ambulance 8 or 15 min, fire 10 min; user can change it).
- `max`: the routing `cutoff` (default 40 min).

## Output
- A colour for the time, and a legend.

## Rules
1. A colour means a share of the limit, never fixed minutes. The same colour means the same thing ("well within", "at the limit", "missed it") whatever the limit and max are.
2. **Under the limit** (0 < time ≤ limit): 10 equal steps from 0 to the limit. Step `i` (0–9) covers `(i·limit/10, (i+1)·limit/10]`. Its colour is the linear sRGB mix from `#FCFDBF` (pale yellow, step 0) to `#FEA16E` (orange, step 9) at `i/9`.
3. **Over the limit** (limit < time < max): 10 equal steps from the limit to max. Step `j` (0–9) covers `(limit + j·(max−limit)/10, limit + (j+1)·(max−limit)/10]`. Its colour is the linear mix from `#969696` (grey, step 0) to `#F2F2F2` (almost white, step 9) at `j/9`. Slower is lighter.
4. **White** `#FFFFFF`: time ≥ max, `over_cutoff` or `unreachable`. White = white spot.
5. A time of exactly 0 takes step 0 of rule 2.
6. The legend shows both parts with their minutes for the current limit and max, and a line at the limit.
7. When the limit or max changes, the steps are recomputed; the colours stay the same.

## Examples
- Limit 8, max 40: under-limit steps are 0.8 min wide; a street at 4 min is step 4 (between yellow and orange); a street at 8 min is step 9 (orange).
- Limit 8, max 40: over-limit steps are 3.2 min wide; a street at 9 min is step 0 (darkest grey); a street at 39 min is step 9 (almost white).
- Limit 15: a street at 8 min is step 5, so it is lighter than with limit 8.
- A building 900 m from any road is `unreachable` → white.

## Out of scope
- Colours for compare (core/view/style).

## Open questions
- 
