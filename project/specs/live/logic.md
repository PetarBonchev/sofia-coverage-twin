# live/logic — The live twin

## Dependencies
- scenarios/data
- kpis/logic
- weather/data
- compare/logic

## Input
- The `now` reference scenario (current time, live weather, current stations).
- The weather forecast for the next 24 hours.

## Output
- Every hour: the coverage and KPIs for now and for each of the next 24 hours.
- A history of the headline KPIs.
- Alerts when coverage drops.

## Rules
1. Every hour on the hour, the worker runs the `now` scenario and 24 forecast scenarios (each next hour with its forecast weather), for both services.
2. The headline KPIs of every run are kept for `live_history_days` (parameter, default 7 days).
3. An **alert** is raised when a headline KPI for now or any of the next 24 hours is more than `alert_drop_pp` (parameter, default 5 percentage points) below the same hour one week earlier.
4. An alert names the service, the hour, the KPI and the cause that differs from the week before (weather, works, busy crews), and offers to run recommend in `move` mode for that hour.
   Readings (P7-06): the sync service submits a `live` job at minute 0 of every hour and the worker runs it, as it holds the road graph. Each of the 25 scenarios has `weather: live`, so a future hour uses its forecast. The hours are 25 hours in a row on the clock of the world, so the days the clocks change have no doubled or missing hour. The history row of an hour and service keeps the headline KPI and what the run used for that hour: weather condition, number of works, busy crews. "The same hour one week earlier" is the value from the latest run made by that hour a week ago (its own `now` run, else the last forecast). The cause is every one of weather, works and busy crews that differs from that row; today the `now` scenario has no live works or busy crews, so only weather can differ. The recommend offer is `move` with the recommend default `k` = 2 for that hour. The app reads `GET /api/v1/live?service=`: the headline KPI for the past 24 hours (each hour as its own run found it), now and the next 24 hours (the latest run), and the alerts of the latest run, each with `message_key` and `params`.
5. In the app, when the scenario is `now`:
   - the results panel shows a line chart of the headline KPI for the past 24 hours and the next 24 hours, with the limit hour marked;
   - an alert shows as one sentence at the top of the results panel in the warning colour (core/view/usability rule 4), with the recommend action.

   Readings (P6-14): the scenario is `now` when it is the current hour with live weather, no holiday and no changes. The chart shows the service chosen in the top strip: measured hours as a solid line, the forecast dashed from now on, "now" (the hour the live run is for) as a vertical line in the middle, alert hours ringed in the warning colour, a crosshair and tooltip on hover, and the values as a table on request. The soonest alert of that service is the sentence; its action sets the scenario to that hour and runs recommend in move mode at once. The panel asks for the live view again every 5 minutes (starting value: well inside the hourly run).

## Examples
- Snow forecast for tomorrow 07:00 → ambulance `reached_8` at 08:00 is 9 points below last week → alert: "Ambulance coverage at 08:00 tomorrow drops to 18.4% (snow). Recommend moves?"

## Out of scope
- Live positions of vehicles.
- Sending alerts outside the app (e-mail, SMS).

## Open questions
- 
