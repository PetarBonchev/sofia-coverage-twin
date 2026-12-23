# Travel-time validation

## Traffic pattern against buses, 23 December 2026

Data source: „Център за градска мобилност“ ЕАД / Столична община, vehicle
positions, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), confirmed in
the city's [terms](https://www.sofia.bg/documents/d/guest/obsi-uslovia-danni)
(art. 4 and 7, read 2026-12-23). Archived by Stanislav Suslov, *Sofia public
transport: raw GTFS-Realtime feeds and static feed snapshots*, 2026-11-01 to
2026-11-30, [Zenodo record 25096648](https://zenodo.org/records/25096648).
Changes made here: trams and unusable positions left out, the rest matched to
OpenStreetMap roads and summed by place and hour. This is our own analysis; neither the
city nor ЦГМ has approved it. Full table: [bus-traffic.json](bus-traffic.json). Method: validation/logic.

12.1 million samples over 2.8 million km, trams left out. Extra time over
the quiet hours, in seconds per km, weighted by distance:

| | buses | model |
|---|---|---|
| Mon–Fri | 27.2 | 27.4 |
| Mon–Fri 08:00 | 46.0 | 44.6 |
| Mon–Fri 13:00 | 27.8 | 29.2 |
| Mon–Fri 17:00 | 64.2 | 54.4 |
| Saturday | 16.0 | 11.3 |
| Sunday | 11.5 | 6.8 |

Mon–Fri by road type:

| | buses | model |
|---|---|---|
| trunk | 22.6 | 23.2 |
| primary | 32.3 | 31.5 |
| secondary | 37.8 | 29.1 |
| tertiary | 19.7 | 26.0 |
| residential | 21.9 | 17.3 |

- The common factor `k` is 1.03.
- **Road weights stay.** Fitted weights (secondary 1.31, tertiary 0.61) gave a
  mean held-out error of 8.05 s/km against 7.96 for the current ones, over 25
  splits. The first version of the rule used one split, where the fit won
  (9.56 against 10.26); it was replaced because that did not hold up.
- The model shows less extra time than buses at weekends and at 17:00. Longer
  boarding could explain part of it, so the TomTom table stays.
- This checks the pattern of slowdown, not the travel time of a car. Streets
  without buses are not covered. November only: no summer or holiday season.

# Earlier: the Google sample, 13 December 2026 (dropped)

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
