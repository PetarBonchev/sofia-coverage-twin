---
id: Q6
status: answered
blocks: P7-02
asked: 2026-12-11
answer: Use the recommended values (roundabout 8, signal_crossing 10, crossing 2, intersection 4 s) as starting values. Numbers like these are not questions from now on (CLAUDE.md step 5).
---
validation/logic rule 2 compares against Google times by running segment-time in `car` mode, with `car` node delays. core/logic/travel-time/intersections leaves the `car` delay open for `roundabout`, `signal_crossing`, `crossing` and `intersection` (only `traffic_signals` 20 s and `none` 0 s are given), and validation rule 6 says `car` node delays are not tuned. So car mode cannot run on Sofia: 42,000 of 70,000 nodes have an open delay.

Recommendation, as fixed values (not tuned):

| node_type | `car` delay s |
|---|---|
| roundabout | 8 |
| signal_crossing | 10 |
| crossing | 2 |
| intersection | 4 |

Reasoning: a car yields at roundabouts and unsignalled intersections where the emergency vehicle does not; a signalled crossing is red for cars part of the time (about half of the signal's 20 s); an unsignalled crossing costs a short slowdown.

P7-02 is also waiting for the Routes API key (Q1).
