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
5. A scenario is compared against a baseline: the same scenario with no `works`, `stations`, `additions`, `incidents` or `parameters` changes.

## Examples
- `{ time: 2027-01-15 08:00, weather: snow, works: [Tsarigradsko shose, full, both], incidents: [building X, 0 ambulance, 2 fire] }`.

## Out of scope
- Incident types (fire, medical, …): an incident only states how many crews of each service it needs.
- Several moments in one scenario.

## Open questions
- none
