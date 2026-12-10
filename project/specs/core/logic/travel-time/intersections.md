# core/logic/travel-time/intersections — Delay at nodes

## Dependencies
- core/data/road-network

## Input
- `node_type` of the node at the end of a segment.

## Output
- Delay in seconds.

## Rules
1. A fixed delay is added per node type.
2. The delay does not depend on the hour; hourly congestion is already in time-of-day.

| node_type | delay s |
|---|---|
| traffic_signals | research |
| roundabout | research |
| crossing | research |
| intersection | research |
| none | 0 |

## Examples
- `none` → 0 s.

## Out of scope
- Turn direction, signal timing.

## Open questions
- Research the delays per node type for an emergency vehicle with sirens.
