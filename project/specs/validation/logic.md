# validation/logic — Checking travel times against real traffic

## Dependencies
- core/data/sources
- core/logic/travel-time/segment-time
- core/logic/routing

## Input
- Bus and trolleybus positions of Sofia's public transport, archived every 45 s ([Zenodo](https://doi.org/10.5281/zenodo.22285128), CC BY 4.0).
- Recorded car drives (GPX): positions with times.
- The travel-time parameters with their current values.

## Output
- How the slowdown by hour and road type compares with the buses, and the error of our times against the car drives.
- Calibrated parameter values, kept only when they lower the error.

## Rules
1. **Sources must allow storing and reuse.** Google Maps times are not used: its terms forbid keeping them and building on them.
2. **Traffic pattern, from buses**
   - Trams are left out. A sample is two consecutive positions of one vehicle on one trip, 30–120 s apart, at most 100 km/h, both within 25 m of a road of the same type. The first and last 200 m of a trip are left out (waiting at the terminus).
   - Samples are grouped by place: 200 m cell, direction (8 headings) and road type. Slowness = total time / total straight distance, in s/km.
   - **Extra time** of a place in an hour = its slowness − its slowness in the quiet hours (05, 22 and 23). Time at stops and slow acceleration are in both, so most of it cancels.
   - The model's extra time for the same samples: `3600 / base speed × road_weight × (city_congestion − city_congestion in the quiet hours)`.
   - Compared per road type, day group (Mon–Fri, Sat, Sun) and hour 06–21. A place counts with ≥ 20 quiet samples and ≥ 10 in the hour; a comparison needs ≥ 10 places.
3. **What buses cannot say**: how fast a car is. Boarding also takes longer at rush hour, and bus lanes hide some queues. One common factor `k` between bus and model extra time is therefore fitted and reported, and the level of `city_congestion` and the base speeds are never tuned on buses.
4. **Travel time, from car drives**: each drive is one trip in `car` mode (no overspeed, no emergency bonus, no contraflow, `car` node delays). Error per trip: `|ours − real| / real`. The main number is the median over all trips; the 90th percentile is reported next to it.
5. **Aim**: a median error around 15% on car drives, so the product is useful. It is a direction, not a pass/fail gate. Until there are drives, the travel times count as unchecked.
6. **Sets**: buses: one day in five and one place in five are held out, fitting uses the other places on the other days, and the error is taken on the held-out places on the held-out days. This is repeated for all 25 combinations; the error that counts is their average, because one split can favour new values by luck. Drives are split once, every fifth held out.
7. **Calibration**
   - Buses tune only `road_weight`, relative to each other: the average over the sampled distance stays as it was. Each weight stays within 50–150% of the research value. Types with too few comparisons keep their value.
   - Drives tune the parameters both vehicles share together (base speeds, `city_congestion` scaling, season factors, road weights), each within 70–130% of the research value.
   - Emergency-only values (overspeed, emergency bonus, contraflow, `emergency` node delays) and `car` node delays are not tuned.
   - Values are kept only if the held-out error is lower than with the current values. Changed defaults go through the parameter specs, with the measurement as the reason.
   - There is no loop until the aim is met: a run is started on purpose (new sample, new data, a model change).
8. **History**: every drive calibration is saved with its date, data version, parameter values and both errors. Bus runs are kept as reports in `research/`.
9. **Report**: buses: extra time by road type and hour, `k`, average held-out error before and after, and in how many of the 25 splits the fit won. Drives: median and 90th-percentile error, by road type and by hour, and the history of runs.

## Examples
- Primary road, base 50 km/h, weight 1.2, congestion 0.75 at 08:00 against 0.12 in the quiet hours → 72 × 1.2 × 0.63 = 54 s/km extra.
- A drive Lyulin → Mladost, Tue 08:00: real 34 min, ours 29 min → error 14.7%.
- A run lowers the fitting error but raises the held-out error → the new values are not kept.

## Out of scope
- Emergency-vehicle speeds: they cannot be checked against normal traffic; overspeed and emergency bonus stay as researched.
- Streets without buses, until car drives cover them.

## Implementation choices
- All thresholds in rule 2 are starting values: 45 s polling makes one-step pairs about 45 s, 200 m is about the distance covered in one step, and the quiet hours are the emptiest ones with regular service.
- The bus error is the mean absolute difference between observed and `k` × model extra time, each comparison weighted by its sampled distance. `k` is fitted on the fitting set for each set of weights.
- The archive stays outside the repo. Only the aggregated report is committed.
- Wherever bus results are shown: name „Център за градска мобилност“ ЕАД / Столична община as the source, link CC BY 4.0, say how the data was processed, and do not suggest they approved it (the city's data terms, art. 7 and 9).

## Ambulance model checks (core/logic/ambulance-availability)
- Travel only from the central base and substations, all crews free: share of residents within 8 min, against 22.6 % (Todorov, Sofia University; research/ambulance-model.md).
- Transports per hospital from the model against the 2023 counts.
- Kilometres driven per year (calls × mean drive to the call, to the hospital and back) against 2.5 million (ЦСМП София 2024).
- Each check reports the model's number, the real one and the gap; the ambulance parameters (`hospital_share`, `scene_time_s`, `handover_s`, `ambulance_crews_on_duty`, the hour curve) are tuned as calibration runs, like the travel-time parameters.
