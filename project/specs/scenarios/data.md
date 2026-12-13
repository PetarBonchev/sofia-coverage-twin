# scenarios/data — What a scenario is

A scenario is the full set of inputs for one calculation. It describes one moment; nothing moves over time.

## Dependencies
- core/data/road-network
- core/data/population

## Input
- none (this spec defines the scenario itself)

## Output
- A scenario with the fields below. Every field has a default, so an empty scenario is valid.

| Field | Content | Default |
|---|---|---|
| `time` | date and hour; `holiday` flag | now; `holiday = false` |
| `weather` | `live` (Open-Meteo for `time`) or one condition from core/logic/travel-time/weather | `live` |
| `works` | list of: street segments, `partial` or `full`, direction (`both` or one) | empty |
| `stations` | list of changes: add (service, location, crews), move (id, location), remove (id), set crews (id, crews, busy crews) | no changes |
| `additions` | list of placed presets, single buildings and drawn roads (future-district/data) | empty |
| `incidents` | list of: location, ambulance crews needed, fire crews needed | empty |
| `parameters` | overrides of any parameter from the specs | no overrides |

## Rules
1. Day type comes from the date (`mon` … `sun`); if `holiday = true`, the day type is `holiday`.
2. Month comes from the date.
3. Season comes from the date, using the season date ranges from core/logic/travel-time/time-of-day.
4. Incidents are handled in list order (see core/logic/dispatch).
5. Comparing scenarios is defined in compare/logic.
   Readings (P6-06): station changes are kept short as the user edits. A station keeps at most one move and one set-crews change; moving or changing the crews of an added station edits its add (while none of its crews are busy); setting crews back to the base number with none busy drops the change; removing a station drops its other changes, and removing an added station takes its add back (later `newN` ids move down by one). On the map a new station is placed by choosing its service and crews and clicking the map; a station is chosen by clicking it (the Crews action asks for that click); `Esc` cancels placing.
   Readings (P6-07): in the Works task picking is always on: a click marks the street whose line passes closest to it. A new works entry takes the two options in the action bar (`full` and `both` directions to start); a click on a street that already has works removes them. The two options are buttons that move to their next value on each click (closed ↔ partly closed; both directions → one heading → the other heading); they set the next works and edit the works just placed or chosen from the list, and a click off the streets lets go of the chosen works. "One direction" names the directed segment of that direction (the two directions of a street are two segments with swapped end nodes), shown as its compass heading. On the map closed streets are dashed in the error colour and partly closed ones in the warning colour, with a legend while there are works.

## Examples
- `{ time: 2027-01-15 08:00, weather: snow, works: [Tsarigradsko shose, full, both], incidents: [building X, 0 ambulance, 2 fire] }`.

## Out of scope
- Incident types (fire, medical, …): an incident only states how many crews of each service it needs.
- Several moments in one scenario.

## Open questions
- none

Interactive edits use the per-tab queue in core/stack. Older responses cannot replace a newer revision.
