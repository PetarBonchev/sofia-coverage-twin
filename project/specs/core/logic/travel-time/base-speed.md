# core/logic/travel-time/base-speed — Base speed of a segment

## Dependencies
- core/data/road-network

## Input
- Segment `speed_limit_kmh`, `road_type`.

## Output
- Base speed in km/h.

## Rules
1. The defaults are typical free-flow speeds of a normal car, not legal limits: with `overspeed` they land near measured emergency speeds.
2. Base speed = default for `road_type` from the table below.
3. If `speed_limit_kmh` is set and lower than the default, base speed = `speed_limit_kmh`.
4. Road types not in the table use the `other` row.
5. Values: project/research/parameters.md (§1), starting points for calibration (validation/logic).

| road_type | default km/h |
|---|---|
| motorway | 100 |
| trunk | 70 |
| primary | 50 |
| secondary | 45 |
| tertiary | 40 |
| residential | 30 |
| service | 15 |
| other | 25 |

## Examples
- Residential segment, no limit → 30.
- Residential segment with `speed_limit_kmh = 50` → 30 (the default is lower).
- Primary segment with `speed_limit_kmh = 40` → 40.

## Out of scope
- Per-street measured speeds.

## Open questions
- 
