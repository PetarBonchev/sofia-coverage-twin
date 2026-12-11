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
| roundabout | 6 | 8 (starting value) |
| signal_crossing | 2 | 10 (starting value) |
| crossing | 1 | 2 (starting value) |
| intersection | 2 | 4 (starting value) |
| none | 0 | 0 |

Starting values for `car` (Q6): a car yields at roundabouts and unsignalled intersections where an emergency vehicle does not; a signalled crossing is red for cars part of the time (about half the 20 s of a signal); an unsignalled crossing costs a short slowdown. They are not tuned (validation/logic rule 6).

## Examples
- `none` → 0 s.
- `traffic_signals`, emergency → 5 s; car → 20 s.

## Out of scope
- Turn direction, signal timing.

## Open questions
