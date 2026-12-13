# core/view/settings — Settings screen and model parameters

## Dependencies
- core/view/layout
- core/view/usability
- core/data/stations
- scenarios/data

## Input
- Every parameter named in the specs, with its default, unit and spec (`server/src/sct/parameters.py`).
- Base values the user has saved.

## Output
- Saved base values of the parameters, used by every run unless a scenario overrides them.

## Rules
1. Settings has three sections: Language, Stations (base crews per station, as now), and Model.
2. **Model** lists every parameter that changes a result, grouped by what it acts on: Ambulances, Time limits, Travel time, Routing, Weather, Population, Recommend, Districts, Live, Data and quality. Each row shows a translated name, a one-line meaning, the value with its unit, and the default when the value differs from it.
3. Numbers and maps of numbers (e.g. `limit_s` per service, `base_speed_kmh` per road type) are edited in place. Large tables (`city_congestion`, `hour_curve`, `preset_criteria`, `degurba`, `fog_weather_codes`) are shown read-only with their source; they are changed in the repo.
4. Times are shown and typed in the unit people think in (minutes for limits and cutoff, seconds for delays, km/h for speeds) and stored in the spec's unit.
5. Each parameter has a valid range. A value out of range is not saved and the row says why. Each row and each group has Reset to default.
6. Saved base values apply to every scenario; a scenario's own `parameters` (scenarios/data) still win. Results computed with other values are shown as out of date, and the next run uses the new values.
7. Values that came from research are marked "starting value" with a link to the research note.
8. The screen scrolls with the same thin scrollbar as the side panels (core/view/layout rule 2).
9. All text through translation keys (en and bg).

## Examples
- The user changes the ambulance limit from 8 to 10 min → the KPI is named "reached in 10 min" (kpis/logic rule 5) and the current results are marked out of date.
- The user types −5 for `walk_speed` → not saved: "between 1 and 10 km/h".

## Out of scope
- Per-user settings; the values are shared by everyone using the server.

## Open questions
-
