# Travel-time validation, 13 December 2026

## Offline checks

The dry plan used Sofia version 2026-12-13 and Monday 21 December 2026.
The seeded sample contained 100 pairs with three departure times each.
All three departures of each of the 20 check pairs stayed together.
The car model ran on the 72,013-node graph. It returned 297 finite times.
All 60 check trips were reachable.

Three trips from one fitting pair were unreachable. A separate component
check on the road graph placed the origin in the main component of 71,330
nodes and the destination in a six-node component. Even ignoring road
direction there was no connection. Keep those trips in the unreachable
count. Dropping the pair from the sample would hide a network limitation.

A separate integration check used synthetic durations for five pairs on
the same graph. It exercised the joint search, check split, decision and
database history in a disposable copy. The transaction was rolled back.
No comparison score or fitted value from that exercise is a traffic measurement.

## Pending live measurements

The server and local environment have no configured `GOOGLE_ROUTES_API_KEY`.
Board question Q1 defers the key. No Google requests were made. P7-02
remains blocked for recorded responses, measured errors and a real
calibration run. The existing fixture remains labelled as a stand-in.

The [validation commands](../README.md#travel-time-validation) plan a
fresh future weekday and resume partially collected samples. Confirm
the project's remaining quota before running collection. The 330-attempt
local counter cannot see use by other applications. Record the real
response examples, review unreachable counts and report the median
and 90th percentile by hour and starting road type. Compare the held-out
errors before adopting any new settings.
