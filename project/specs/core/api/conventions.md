# core/api/conventions — Rules every endpoint follows

## Dependencies
- core/data/sources
- data-sync/data

## Input
- None. Each feature's `api` spec lists its own endpoints and fields and follows these rules.

## Output
- One way to name, call, version and fail for every endpoint.

## Rules
1. **Standards**: served by pygeoapi.
   - Data is OGC API Features: streets, buildings, stations, population, districts, candidate sites.
   - Computations are OGC API Processes: routing, dispatch, KPIs, recommend, compare, export.
   Readings (P4-03): the processes are `coverage` (routing), `dispatch`, `kpis` and `compare`. Each takes `scenario` or a saved `scenario_id`, plus `data_version`. `compare` takes `a` and `b`, each `{scenario_id}` or `{scenario, data_version}`; `b: "twin"` builds the unchanged twin. Its result repeats `data_version_a` and `data_version_b`, with `data_version` being A's. Dispatch times are whole seconds, like street times. KPI values keep the ids and percentages of kpis/logic (Q8).
   Readings (P4-04): `recommend` takes `service`, `mode`, `k`, `new_crews` and returns the stations, real spots and explanation in one result. `export` takes `format` (`pdf`, `csv`, `gpkg`, `link`), `content` (`scenario`, `compare`, `recommend`), `lang`, `map_png` (base64), `view` and `app_url`. For a comparison or a recommendation, `from_job` names the finished job whose result is on screen, so nothing is computed again; a recommendation must come from its job. The file is served at `/api/v1/jobs/{id}/file`, and the result names it with `filename`, `content_type` and `size_bytes`. A link is returned in the result as `url`.
2. **Paths and names**: everything is under `/api/v1/`. Paths are lower case; JSON fields are `snake_case`.
3. **Units are in the field name**
   - Time in seconds: `time_s`. Distance in metres: `_m`. Area in square metres: `_m2`.
   - Shares as 0–1: `reached_share`.
     Decision (Q8): this applies to fields named `_share`. KPIs keep their kpis/logic ids and percentages (`reached_8: 62.5`), so they mean the same in the API, the exports and the UI.
   - Coordinates in WGS84 (longitude, latitude).
   - Date and time in ISO 8601 with the Sofia offset: `2026-12-15T08:00:00+02:00`.
4. **Data version**: every computation takes the scenario and a `data_version`; every response repeats the `data_version` it used.
5. **Long work**: a computation answers at once with a job id. The job then reports its status (`queued`, `running`, `done`, `failed`) and progress (0–1) until the result is ready.
6. **Errors**: the HTTP status plus a JSON body `{code, message_key, params}`.
   - `code` is a stable machine name; `message_key` is a translation key; `params` fill the message.
   - The server never sends display text. The UI shows the message in its language.
7. **Growth**
   - Fields and endpoints may be added at any time. Clients ignore fields they do not know.
   - Renaming or removing a field or endpoint, or changing what one means, needs a new version (`/api/v2/`).
8. **Language**: the API has no language. Names, codes and keys only.
9. **No login, no keys**: each copy of the app runs on one machine for its user, so anyone using it can read and edit everything.

## Examples
- `GET /api/v1/collections/stations/items` → GeoJSON with `crews_total`, `crews_free`.
- `POST /api/v1/processes/kpis/execution` with a scenario and `data_version: "2026-12-07"` → `{job_id}`; the finished job returns `{data_version: "2026-12-07", reached_share: 0.714, ...}`.
- Unknown scenario → `404 {code: "scenario_not_found", message_key: "error.scenario_not_found", params: {id: "s42"}}`.

## Out of scope
- The endpoints and fields of each feature (its own `api` spec).

## Open questions
- 
