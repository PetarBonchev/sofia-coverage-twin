# core/logic/travel-time/intersections — Delay at nodes

## Dependencies
- core/data/road-network

## Input
- `node_type` of the node at the end of a segment.
- Vehicle mode: `emergency` (default) or `car` (validation/logic).

## Output
- Delay in seconds.

## Rules
1. A fixed delay is added per node type and vehicle mode.
2. The delay does not depend on the hour; hourly congestion is already in time-of-day.
3. Values: project/research/parameters.md (§2), starting points for calibration (validation/logic).

| node_type | `emergency` delay s | `car` delay s |
|---|---|---|
| traffic_signals | 5 | 20 |
| roundabout | 6 | open |
| signal_crossing | 2 | open |
| crossing | 1 | open |
| intersection | 2 | open |
| none | 0 | 0 |

## Examples
- `none` → 0 s.
- `traffic_signals`, emergency → 5 s; car → 20 s.

## Out of scope
- Turn direction, signal timing.

## Open questions
- `car` delays for roundabout, crossing and intersection.
