---
id: Q9
status: answered
blocks: P9-04
asked: 2026-12-13
answer: Option 1: each area shows the chance an ambulance arrives within the target minutes; the KPI is people × chance (the current KPI generalised). Spec: core/logic/ambulance-availability rules 8–9.
---
With busy crews (core/logic/ambulance-availability) an ambulance arrival time is no longer one number per street. What do the ambulance map and its headline KPI show?

Options:
1. The chance a free crew arrives within the limit (e.g. 74 %), with typical (median) and bad-case (90th percentile) times as detail. Headline KPI: people-weighted chance of arrival within 8 min.
2. Keep one time per street: the median time over snapshots. KPIs stay as today.
3. Both, with a View choice between "chance in limit" and "typical time".

Recommendation: 3 with 1 as the default, because the chance is what busy crews change most, while a time keeps the map readable next to fire.
