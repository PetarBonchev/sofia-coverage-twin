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
- `ambulance_calls_per_year` (starting value 136 000: mean of ЦСМП София 2023 and 2024).
- `ambulance_call_hour_curve`: each hour's share of a day's calls (starting value: equal in every hour; no Sofia data by hour). Editable in Settings; EMS demand is usually lowest at night, so a curve would send more crews back to their stations then.
- `ambulance_crews_on_duty` (starting value 30: owner's estimate of crews available in a given hour; press gives 19–40 per shift) (core/data/stations).
- `hospital_share` (starting value 0.28: Sofia 2023, 37 178 of 134 337; national 32 %): the share of calls that end with a transport.
- `scene_time_s` (starting value 1320: 22 min, EMS studies abroad), `handover_s` (starting value 1200: 20 min, estimate).
- Receiving hospitals (core/data/hospitals).
- Population at the hour (core/data/population).

## Output
- For each node and each ambulance limit (8 and 15 min): the chance that a free crew arrives within the limit, 0–1.
- The headline KPI and recommend's target (rules 7–9).

## Rules
1. **Busy share.** p = calls per hour × mean time a crew is tied to one call ÷ crews on duty, capped at 0.95. The mean time is travel to the call (city mean from routing) + `scene_time_s` + `hospital_share` × (travel to the hospital + `handover_s`).
2. **Step 1 (busy crews).** Each crew is free with chance 1 − p, independently; free crews start at their station. A node's arrival is the fastest free crew.
3. **Step 2 (where free crews are).** A free crew is where its last call left it: at the hospital after a transport, otherwise at the patient's address, drawn from population cells at that hour (a few hundred cells, not every building). It then drives back to its home station; if no new call reaches it during the drive back, it is at the station. So the share of free crews at stations follows from the calls in that hour and the drive back: few calls (a quiet night, with an hour curve) leave most crews at their stations, many calls leave them spread over the city. Stations stay on the map as the crews' homes.
4. The patient goes to a receiving hospital by core/data/hospitals shares (2023 counts), the nearer one more likely; hospitals without a share take the nearest-hospital rule.
5. The result is computed from sampled snapshots of the fleet (each crew's state drawn by rules 2–3) over travel tables precomputed from every possible start point; the number of snapshots is a parameter (starting value 500). The draws use a fixed seed, the same in every run, so a run repeats exactly (undo gives back the same numbers) and two scenarios differ only by what was changed.
   Reading (F4): a future district adds calls, it does not move the others. The address cells of the existing city are drawn from its own people, the district's from the district's. A crew whose last call falls in the district (chance: the district's share of all people present) starts there; every other crew stays exactly where it is without the district. Before this, one new village moved crews all over the city and 1,300 people on its far side seemed to gain cover.
5a. **Scenario changes.** Crews set at a station in a scenario are that station's crews on duty. Crews marked busy (`busy-crews`) are out for certain, on top of the busy share of rule 1. A new station adds its crews to those on duty.
5b. **Speed.** Aim for the full model within research/performance.md limits; if it cannot be met, the owner chooses what to coarsen (fewer snapshots, coarser address cells, fewer start points).
6. Fire keeps core/logic/routing unchanged.
7. **Nobody chooses where crews start.** Every ambulance result (coverage, KPIs, incidents, recommend) uses the likely positions of rules 2–5; there is no station-only or best-case variant to pick or compare.
8. **Map.** Each area shows the chance that an ambulance arrives within the limit chosen in the View (8 or 15 min), on the existing coverage colour scale read as a share.
9. **KPIs.** `reached_8` and `reached_15` become the expected share of people present reached in time: Σ people × chance ÷ Σ people (kpis/logic). With every chance 0 or 1 this is the KPI as before. `avg_time` and `p90_time` are taken over all snapshots, weighted by people.
10. **Incidents** (core/logic/dispatch): in each snapshot the needed crews are taken from the free crews nearest in time. The incident shows the chance the first crew arrives within the limit, the median first and full arrival, and the chance crews are missing. Around the incident the map draws its **perimeter**: the area from which a crew reaches the incident within the limit (travel time to the incident, so one-way streets count in the right direction, including `turnout_s`). The likely crew positions are shown faintly, so those inside the perimeter are the ones that arrive in time; the chance shown is the share of snapshots with a free crew inside it. The route drawn is from the start point (station, hospital or address cell) that most often sends the first crew. Crews sent become busy in the snapshots used for the rest of the city.
11. **Recommend** (recommend/logic) maximises the headline of rule 9: expected people reached in time (maximum expected covering). A candidate's travel table is computed once and reused over the snapshots; the optimiser may shortlist candidates with station-only coverage for speed, but ranks and reports with rule 9.

## Out of scope
- Crews moving to cover gaps (dynamic redeployment).
- Calls varying by hour of day (no data found; equal spread).

## Open questions
- 
