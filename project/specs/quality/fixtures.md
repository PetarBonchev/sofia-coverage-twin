# quality/fixtures — Test data

## Dependencies
- core/data/road-network
- core/data/population
- core/data/stations

## Input
- None: fixtures are made once and kept in the repo.

## Output
- Small data sets every test can load in seconds, with answers known in advance.

## Rules
1. **Test city**: a made-up town of 5 × 5 streets, 200 m apart, with:
   - one one-way street, two traffic lights, one roundabout
   - one ambulance and one fire station at opposite corners, each with 2 crews
   - population points with round numbers of residents and a `day_ratio`
   - two districts that split the town in half
   - one building 900 m from any road (unreachable)
2. For the test city, the expected times, KPIs and dispatch results are worked out by hand and stored next to it. Tests compare against them.
3. **Real sample**: a small cut of the real OSM extract (one Sofia district) for loader tests.
4. **Recorded responses**: Open-Meteo forecast and archive, and Routes API answers, saved once and replayed; tests never call the internet.
5. A fixture changes only together with its expected answers, in one commit.

## Examples
- Routing test: ambulance station at the north-west corner, empty roads → the south-east corner is reached at the stored time.

## Out of scope
- Performance tests on the whole city (measured on real data).

## Open questions
- 
