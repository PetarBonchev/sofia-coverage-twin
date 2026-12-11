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
5. In the app, when the scenario is `now`:
   - the results panel shows a line chart of the headline KPI for the past 24 hours and the next 24 hours, with the limit hour marked;
   - an alert shows as one sentence at the top of the results panel in the warning colour (core/view/usability rule 4), with the recommend action.

## Examples
- Snow forecast for tomorrow 07:00 → ambulance `reached_8` at 08:00 is 9 points below last week → alert: "Ambulance coverage at 08:00 tomorrow drops to 18.4% (snow). Recommend moves?"

## Out of scope
- Live positions of vehicles.
- Sending alerts outside the app (e-mail, SMS).

## Open questions
- 
