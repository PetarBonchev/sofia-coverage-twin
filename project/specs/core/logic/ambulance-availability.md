# core/logic/ambulance-availability — Busy ambulance crews and where free ones are

## Dependencies
- core/logic/routing
- core/data/stations
- core/data/population
- kpis/logic
- research: project/research/ambulance-model.md

## Why
Fire crews wait at their stations; ambulances mostly do not. A crew is often on a call, at a hospital or free at the last patient's address. Treating every ambulance as free at its station overstates coverage.

## Input
- Ambulance stations and their crews on duty.
- `ambulance_calls_per_year` (starting value 136 000: mean of ЦСМП София 2023 and 2024), spread equally over the hours of the year.
- `ambulance_crews_on_duty` (starting value 30: owner's estimate of crews available in a given hour; press gives 19–40 per shift) (core/data/stations).
- `hospital_share` (starting value 0.28: Sofia 2023, 37 178 of 134 337; national 32 %): the share of calls that end with a transport.
- `scene_time_s` (starting value 1320: 22 min, EMS studies abroad), `handover_s` (starting value 1200: 20 min, estimate).
- Receiving hospitals (core/data/hospitals).
- Population at the hour (core/data/population).

## Output
- For each node: the measure set by Q9 (chance that a free crew arrives within the limit, and typical and bad-case times).

## Rules
1. **Busy share.** p = calls per hour × mean time a crew is tied to one call ÷ crews on duty, capped at 0.95. The mean time is travel to the call (city mean from routing) + `scene_time_s` + `hospital_share` × (travel to the hospital + `handover_s`).
2. **Step 1 (busy crews).** Each crew is free with chance 1 − p, independently; free crews start at their station. A node's arrival is the fastest free crew.
3. **Step 2 (where free crews are).** A free crew is at its station, at a hospital, or at a recent patient's address, in shares that follow from rule 1's times: after a transport it is free at the hospital; otherwise at the patient's address, drawn from population cells at that hour (a few hundred cells, not every building).
4. The patient goes to a receiving hospital by core/data/hospitals shares (2023 counts), the nearer one more likely; hospitals without a share take the nearest-hospital rule.
5. The result is computed from sampled snapshots of the fleet (each crew's state drawn by rules 2–3) over travel tables precomputed from every possible start point; the number of snapshots is a parameter (starting value 500).
6. Fire keeps core/logic/routing unchanged.

## Out of scope
- Crews moving to cover gaps (dynamic redeployment).
- Calls varying by hour of day (no data found; equal spread).

## Open questions
- Q9 what the ambulance map and KPIs show; Q10 whether placed incidents use it; Q11 what recommend optimises.
