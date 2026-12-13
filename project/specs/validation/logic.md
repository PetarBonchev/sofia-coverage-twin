# validation/logic — Checking travel times against real trips

## Dependencies
- core/data/sources
- core/logic/travel-time/segment-time
- core/logic/routing

## Input
- Sample trips: start point, end point, departure day and hour, and the real driving time from Google Maps.
- The travel-time parameters (base speeds, node delays, congestion, season factors, road weights) with their current values.

## Output
- The error of our times against the sample, and a short report.
- Calibrated parameter values, kept only when they lower the error.

## Rules
1. **Sample**
   - Collected automatically through the Google Maps Routes API (driving, with traffic), within its free monthly allowance; it needs an API key.
   - 100 start–end pairs. Points are picked at random, weighted by residents, so trips start and end where people live; a pair is kept only if the straight-line distance is 2–15 km.
   - Each pair is asked for 3 departures: workday 08:00, workday 17:30, night 03:00. That gives 300 trips.
2. **Normal car**: the comparison runs segment-time in `car` mode (no overspeed, no emergency bonus, no contraflow, `car` node delays), because the sample times are for normal cars.
3. **Error** per trip: `|ours − real| / real`. The main number is the median over all trips; the 90th percentile is reported next to it.
4. **Aim**: a median error around 15%, so the product is useful. It is a direction, not a pass/fail gate; a later aim can be lower.
5. **Sets**: the sample is split once into a fitting set and a check set. Calibration only looks at the fitting set; the error that counts is on the check set.
6. **Calibration**
   - The parameters both vehicles share are tuned together (base speeds, `city_congestion` scaling, season factors, road weights), since changing one moves the effect of the others. Each has a lower and upper bound.
   - Emergency-only values (overspeed, emergency bonus, contraflow, `emergency` node delays) and `car` node delays are not tuned.
   - The values from research are the starting point.
   - One calibration run fits all parameters on the fitting set, then measures the check set.
   - A run's values are kept only if the check-set error is lower than the kept values' error; otherwise the kept values stay.
   - There is no loop until the aim is met: a run is started on purpose (new sample, new data, a model change).
7. **History**: every run is saved with its date, data version, parameter values and both errors.
8. **Report**: the median and 90th-percentile error, the error by road type and by hour, and the history of runs.

## Examples
- Trip Lyulin → Mladost, Tue 08:00: real 34 min, ours 29 min → error 14.7%.
- A run lowers the fitting-set error from 19% to 12% but raises the check-set error from 17% to 18% → the new values are not kept.

## Out of scope
- Emergency-vehicle speeds: they cannot be checked against normal-car trips; overspeed and emergency bonus stay as researched.

## Implementation choices

- Starting split is 80 fitting and 20 check pairs, every fifth pair in seeded draw order held out. All three hours of each pair stay together to avoid leakage.
- Use the selected Sofia workday for all departures. Score 17:30 with the 17:00 model hour. Attribute a trip to its starting road class. Count unreachable model trips separately and omit them from relative error statistics.
- Starting search uses 18 joint proposals with decreasing step sizes, bounded to 70–130% of each research default. This limits cost and drift with only 240 fitting trips. One multiplier scales the entire congestion table. A run starts at the research defaults and competes against the last accepted settings for this sample and road version.
- History includes rejected proposals at the run level. The accepted settings apply to subsequent validation reports. They can be used as scenario overrides. Published model defaults stay reproducible.
- The collector uses [Google computeRoutes](https://developers.google.com/maps/documentation/routes/reference/rest/v2/TopLevel/computeRoutes) with traffic-aware driving. A local monthly ceiling of 330 attempts allows one 300-call batch and 10% retry headroom. It cannot track use of the same key elsewhere. Use a dedicated project quota within the available allowance.

## Ambulance model checks (core/logic/ambulance-availability)
- Travel only from the central base and substations, all crews free: share of residents within 8 min, against 22.6 % (Todorov, Sofia University; research/ambulance-model.md).
- Transports per hospital from the model against the 2023 counts.
- Kilometres driven per year (calls × mean drive to the call, to the hospital and back) against 2.5 million (ЦСМП София 2024).
- Each check reports the model's number, the real one and the gap; the ambulance parameters (`hospital_share`, `scene_time_s`, `handover_s`, `ambulance_crews_on_duty`, the hour curve) are tuned as calibration runs, like the travel-time parameters.
