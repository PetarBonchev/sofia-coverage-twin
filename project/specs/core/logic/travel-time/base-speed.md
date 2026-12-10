# core/logic/travel-time/base-speed — Base speed of a segment

## Dependencies
- core/data/road-network

## Input
- Segment `speed_limit_kmh`, `road_type`.

## Output
- Base speed in km/h.

## Rules
1. If `speed_limit_kmh` is set, base speed = `speed_limit_kmh`.
2. Otherwise base speed = default for `road_type` from the table below.
3. Road types not in the table use the `other` row.

| road_type | default km/h |
|---|---|
| motorway | research |
| trunk | research |
| primary | research |
| secondary | research |
| tertiary | research |
| residential | research |
| service | research |
| other | research |

## Examples
- Segment with `speed_limit_kmh = 60` → 60.

## Out of scope
- Per-street measured speeds.

## Open questions
- Research the default speeds per road type (Bulgarian law: 50 km/h in settlements unless signed otherwise).
