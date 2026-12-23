# compare/logic — Comparing two scenarios

## Dependencies
- scenarios/data
- kpis/logic
- core/logic/routing

## Input
- Two saved scenarios: A (the one being looked at) and B (the one it is compared with).

## Output
- For every KPI, for the city and each district: value in A, value in B, difference A − B, and whether it is better or worse.
- For every street and every point of the map, per service: time difference A − B in seconds.
- Points that entered or left the white spots, with the number of people.

## Rules
1. Exactly two scenarios are compared.
2. Every run is saved as a scenario; the user picks any two.
3. **Unchanged twin**: a shortcut builds B from A by keeping `time` and `weather` and clearing `works`, `stations`, `additions`, `incidents` and `parameters`. It shows the effect of the user's changes alone.
4. If A has none of those changes, the twin would equal A, so the shortcut is disabled and the user is told there is nothing to compare.
5. **Reference scenarios** come ready: `empty_roads` (next weekday 08:00, `clear`, `city_congestion` set to 0), `now` (current time, live weather), `rush_hour` (next weekday 08:00, `clear`), `snow` (next weekday 08:00, `snow`). The user can mark any saved scenario as a reference too.
   Reading (P6-11): on screen A is the scenario being edited (saved or not) and B is picked from the unchanged twin, the four reference scenarios and the saved scenarios (those marked as references first); a reference is sent as `{"reference": name}`. The twin is the default when A has changes; otherwise it is disabled and Now is chosen. The comparison follows every change to A while compare is on.
   Reading (F1): the comparison is drawn on the map only in the Streets view of Explore, and opening it goes there. In the editing tasks the map shows the normal coverage and what is being edited; the results panel keeps comparing. Its legend on the map says what A is compared with, shows the difference scale and the two white-spot dots, and has a close button; the time scale is hidden meanwhile, so the way out is where the colours are.
   Reading (F4), **small changes**: times are estimates and people are modelled on a grid, so tiny changes say nothing. A place enters or leaves the white spots only when its time for either service changes by at least `SAME_S` = 10 s (the grey band of the difference map, core/view/style). A side with fewer than `WHITE_CHANGE_MIN` = 50 people in all (starting value: about one apartment block entrance or two) is left out, on the map and in the list; with both left out, the panel says there is no notable change. The KPIs keep the exact difference.
6. For KPIs where lower is better (times, `white_spot_people`), a negative difference is better; for percentages, a positive one.
   Readings (P3-02): a time not reached (over the cutoff or unreachable) counts as `cutoff`, as in kpis/logic rule 2, so a street that becomes unreachable shows a positive difference. A street or point that exists in only one of the two (an addition) has no difference (null). The map points are the population points. `people_present`, `residents` get no better/worse; the verdict uses the rounded difference, so a 0 difference is "same". "Next weekday 08:00" is the first Monday–Friday 08:00 after the current time.

## Examples
- A: snow, 08:00, Tsarigradsko shose closed. Twin B: snow, 08:00, nothing closed. → reached_8 A 21.3%, B 23.0%, −1.7 (worse).

## Out of scope
- Comparing more than two scenarios at once.
- Filters across many scenarios.

## Open questions
- none
