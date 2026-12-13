# recommend/logic — Recommended station locations

## Dependencies
- candidate-sites/data
- core/logic/routing
- kpis/logic
- scenarios/data

## Input
- Service: ambulance or fire.
- Mode:
  - `add`: add `k` new stations, each with `new_crews` crews (default 1).
  - `move`: move `k` existing stations; their crews move with them.
  - `redesign`: place all existing stations anew; their crews move with them.
- `k`: number of stations to add or move (default 2). Not used in `redesign`.
- A scenario (conditions under which coverage is calculated).

## Output
- For each recommended station:
  - the ideal point and the headline KPI gain if a station is placed there
  - up to `spot_count` (default 3) nearest real spots within `spot_radius` (default 1 km), each with its headline KPI gain and distance from the ideal point
  - in `move` mode: which existing station moves
- Headline KPI and `white_spot_people` before and after, using the ideal points and using the best real spots.
- An **explanation** for each recommended station and for the whole result (rules 7–10).

## Rules
1. The optimiser places stations only on ideal points.
2. It maximises the service's headline KPI (kpis/logic) under the scenario. For ambulances that is expected people reached in time (core/logic/ambulance-availability rule 11), so a point counts by its chance, not as reached or not.
3. The result must be optimal.
4. After the ideal points are chosen, each one is replaced in turn by each of its real spots (the other stations stay), and the headline KPI is recalculated. Real spots are sorted by that KPI, best first.
5. If an ideal point has no real spot within `spot_radius`, the output says so.
6. The other service is not changed and not considered.
   Readings (P3-03): the optimum is found exactly as an integer program (maximal covering: a point counts when a station reaches it within the headline limit, as in kpis/logic). `add` keeps what existing stations reach; `move` chooses which `k` stations with a free crew to take away and where to put them (a station whose crews are all busy reaches nothing, so moving it changes nothing); `redesign` places every station with a free crew. Moved stations are paired with the chosen points by the smallest total straight distance. The before and after KPIs come from running the changed scenario with the full model; the optimiser's own value is reported next to them.
### Explanation
7. **Gain per station**: the stations are taken one at a time in the order that adds the most first; each shows the people it adds to the headline KPI and to `white_spot_people` given the ones before it.
8. **Runner-ups**: the `runner_up_count` (parameter, default 3) best ideal points not chosen, each with the gain it would have instead of the weakest chosen one.
9. **All KPIs**: the result is compared with its unchanged twin (compare/logic), so every KPI shows before, after and difference, for the city and per district.
10. **Text**: one sentence per station from translation keys filled with the numbers, e.g. "A station at Lyulin 7 adds 18,000 people within 8 min and removes 4,200 from white spots; the best real spot is a parking lot 400 m away." Target T1 (kpis/logic) is stated with the achieved cut.
   Readings (P3-06): gains are in people (people present for ambulance, residents for fire), from the full model. The weakest chosen station (rule 8) is the one whose removal loses the fewest people; runner-ups are ranked with the optimiser's coverage. Rule 9 compares the recommended scenario with the scenario as given (the unchanged twin when the user made no other changes, so the user's own changes stay on both sides). The text is sent as `message_key` + `params` (core/api/conventions rule 6); `place` is the district the station is in; the summary states T1 with the achieved cut.

## Using a result
11. The user takes a result with "Use ideal points" or "Use best real spots". Its station changes go into the scenario after the user's own, each marked as coming from Recommend (`origin: "recommend"` on the change; the server ignores it) and listed as "… · from Recommend".
12. A recommendation replaces the last one: it is asked on the scenario without the changes the last one put in, and using it takes those back first (an added station with every change made to it since; later added stations are renumbered). The user's own changes stay.

## Examples
- `add`, ambulance, `k = 2` → two ideal points, e.g. "+18,000 people", with real spots "parking 400 m away: +16,500".

## Out of scope
- Cost of building or running a station.
- Choosing between services.

## Open questions
- Target calculation time. Set after the first version is measured.
