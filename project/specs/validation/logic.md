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
1. **Normal car**: the comparison uses the model with the emergency factors off (overspeed = 1, emergency bonus = 1), because the sample times are for normal cars.
2. **Error** per trip: `|ours − real| / real`. The main number is the median over all trips; the 90th percentile is reported next to it.
3. **Aim**: a median error around 15%, so the product is useful. It is a direction, not a pass/fail gate; a later aim can be lower.
4. **Sets**: the sample is split once into a fitting set and a check set. Calibration only looks at the fitting set; the error that counts is on the check set.
5. **Calibration**
   - All parameters are tuned together, since changing one moves the effect of the others. Each parameter has a lower and upper bound.
   - The values from research are the starting point.
   - One calibration run fits all parameters on the fitting set, then measures the check set.
   - A run's values are kept only if the check-set error is lower than the kept values' error; otherwise the kept values stay.
   - There is no loop until the aim is met: a run is started on purpose (new sample, new data, a model change).
6. **History**: every run is saved with its date, data version, parameter values and both errors.
7. **Report**: the median and 90th-percentile error, the error by road type and by hour, and the history of runs.

## Examples
- Trip Lyulin → Mladost, Tue 08:00: real 34 min, ours 29 min → error 14.7%.
- A run lowers the fitting-set error from 19% to 12% but raises the check-set error from 17% to 18% → the new values are not kept.

## Out of scope
- Emergency-vehicle speeds: they cannot be checked against normal-car trips; overspeed and emergency bonus stay as researched.

## Open questions
- How the sample is collected (Google Maps Routes API or by hand), how many trips, and how start and end points are chosen.
- The split between fitting and check sets.
- The fitting method.
