# quality/acceptance — End-to-end checks of the finished product

## Dependencies
- quality/fixtures
- core/view/layout

## Input
- The running app on the real data, in a browser.

## Output
- A pass or fail per check, run by Playwright before every release and before the demo.

## Rules
1. Each check runs the whole flow through the UI, from real data to a result on screen.
2. Checks:

   | id | flow |
   |---|---|
   | A1 | Open the app: map, KPIs and data age show for `now` |
   | A2 | Switch service, view and limit: the map and legend change |
   | A3 | Change the time to rush hour and the weather to snow: KPIs drop compared with `empty_roads` |
   | A4 | Close a street: times behind it get worse; the unchanged twin shows the difference |
   | A5 | Add a station and set its crews: coverage around it improves |
   | A6 | Make crews busy: coverage drops where they were |
   | A7 | Add an incident needing 3 fire crews: routes from the stations that send them show |
   | A8 | Place a future district: it connects and its people appear in the KPIs |
   | A9 | Recommend 2 ambulance stations: points, real spots and explanations show; T1 is reported |
   | A10 | Compare two saved scenarios: tables and difference map show |
   | A11 | Export PDF, CSV, link and GeoPackage; the link opens the same view |
   | A12 | Switch to Bulgarian: no English text is left on screen |
   | A13 | A write without the admin key is refused |
   | A14 | Live: the 24-hour forecast line shows and an alert appears when it drops |

3. A release is ready when all checks pass.

## Examples
- A4 on Tsarigradsko shose: Mladost streets get slower; the compare table shows `reached_8` worse.

## Out of scope
- Unit tests of single specs (each task writes its own).

## Open questions
- 
