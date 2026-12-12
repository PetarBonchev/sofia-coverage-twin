# export/logic — Exporting results

## Dependencies
- scenarios/data
- kpis/logic
- compare/logic
- recommend/logic

## Input
- What is on screen: one scenario, a comparison of two, or a recommendation.
- The current map view (position, zoom, active layers).
- The current UI language.

## Output
- **PDF report**, **link**, **CSV** or **GeoPackage**.

## Rules
Reading (P6-12): the Export button of the results panel offers the four formats for what is on screen: the comparison while compare is on, else a shown recommendation, else the scenario. A file downloads as soon as its job is done; a link is shown with a Copy button.

### PDF report (for presenting a decision)
1. Contains, in order:
   1. title and date of generation
   2. the scenario in plain words (every field that differs from its default)
   3. the map as on screen
   4. headline KPIs, then all KPIs, for the city
   5. KPIs per district (table)
   6. for a comparison: A, B and the difference in every table
   7. for a recommendation: each recommended station with its gain and real spots
   8. data sources with the time each was fetched
2. Language = the current UI language.
   Readings (P3-05): the map "as on screen" is a PNG the client captures and sends with the request; without one the report says so. Texts come from the server's own translation files (`sct/i18n/<lang>.json`, English as fallback; Bulgarian in the translation pass). The time is always part of the scenario in plain words. The sources section also lists the quality checks of the data version (core/data/quality rule 5). Fonts: DejaVu Sans, for Cyrillic.

### Link (for sharing a scenario)
3. The link holds the scenario, the data version and the map view.
4. Opening it shows the same scenario with the same data version and the same view.
   Reading (P3-05): `<app url>/?link=<token>`, the token being the zlib-compressed JSON `{v: 1, scenario, data_version, view}` in URL-safe base64. A data version that is gone is handled by data-sync/data rule 5.
   Reading (P6-12): the client reads the token itself, loads the scenario as unsaved, restores the map view (centre, zoom, bearing, pitch, map view and service) and pins the data version: every job it starts then names that version, and the tiles use it while it is loaded, until a new scenario is started. The link leaves the address bar once read. An unreadable link is reported and the app starts as usual.

### CSV (for working with the numbers)
5. One row for the city and one per district; one column per KPI.
6. For a comparison: three columns per KPI (A, B, difference).
7. UTF-8 with BOM, so Excel shows Cyrillic correctly. Headers in the current UI language.
   Reading (P3-05): column ids are the KPI names; the two that both services have get the service in front (`ambulance_avg_time_s`, `fire_p90_time_s`). English headers are the ids themselves (as in the example); other languages translate them.

### GeoPackage (for GIS tools; OGC standard)
8. One file with layers: streets with their times per service, buildings with times, districts with KPIs, stations, and for a recommendation the ideal points and real spots.
9. Coordinates in EPSG:4326; field names as in the API (core/api/conventions).
   Reading (P3-05): district KPI fields are `<service>_<kpi>` plus `white_spot_people`, `people_present`, `residents`; times over the cutoff or unreachable are null.

## Examples
- A comparison exported as CSV → columns `district, reached_8_A, reached_8_B, reached_8_diff, …`.

## Out of scope
- Other GIS formats (GeoPackage covers GIS tools; the data is also in the OGC API).

## Open questions
- none
