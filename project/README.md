# Sofia coverage twin

A digital twin of ambulance and fire coverage in Sofia. What the product does is in `specs/` (start with `specs/product/overview.md`); the build order is on the board (`board/`).

## Run it

```
cp .env.example .env        # then fill in the values
docker compose up -d --build
docker compose ps           # every service should become "healthy"
```

For the browser app, run `npm ci` and `npm run dev` from `project/client/` and open the local Vite URL. Choose a task in the left panel. Start with Explore to inspect a point, run a scenario or edit conditions. The first edit starts the calculation automatically.

## Services (core/stack rule 4)

| Service | What it does | Port | Health check |
|---|---|---|---|
| `db` | PostgreSQL with PostGIS: data, data versions, scenarios, jobs | 5432 | `pg_isready` |
| `api` | The API under `/api/v1/` (pygeoapi) | 8000 | `GET /api/v1/health` |
| `worker` | Takes long jobs from the jobs table; keeps the road graph in memory | – | heartbeat + database |
| `sync` | Refreshes data sources on their schedule (APScheduler) | – | heartbeat + database |
| `tiles` | Martin: vector tiles of streets and buildings from PostGIS | 3000 | `GET /health` |

`api`, `worker` and `sync` share one image built from `server/`.

## Layout

```
project/
  docker-compose.yml   the five services
  .env.example         every secret by name; copy to .env (git-ignored)
  server/              Python package `sct`
    src/sct/api/       API service
    src/sct/worker/    worker service
    src/sct/sync/      sync service
    tests/             pytest
  client/              browser app: Vite, React, TypeScript
  tiles/               Martin image and config
  specs/               what the product does
  board/               tasks, feedback, questions, screenshots
  research/            background research for the specs
  design/              mockups
  tools/               board page builder
```

## Tests

- Server: `docker compose exec api pytest`
- In `client/` run `npm test`, `npm run build` and `npm run e2e`. Install Chromium once with `npx playwright install chromium`. Map checks need the tiles service. Optional real-result fixtures are described in the individual test files.
- For release checks, use an isolated copy of the imported data. Point a separate API and worker at this copy. A13 inserts a historical comparison value and other checks save scenarios. Set `SCT_API_URL`, `SCT_TILES_URL` and `SCT_ACCEPTANCE_DB` to the corresponding services and database, then run `npm run acceptance` in `client/`. See [acceptance checks](specs/quality/acceptance.md) and [measured performance](research/performance.md).

## Travel-time validation

Run these commands from `project/`. The plan uses imported Sofia residents and makes no network requests. Collection needs a server-side `GOOGLE_ROUTES_API_KEY` in the ignored `.env` and available request quota. Recreate the API container when changing its environment. Pick a future non-holiday weekday with `--date YYYY-MM-DD` if needed.

```sh
docker compose exec -T api python -m sct.validation plan
docker compose exec -T api python -m sct.validation collect
docker compose exec -T api python -m sct.validation report
docker compose exec -T api python -m sct.validation calibrate
docker compose exec -T api python -m sct.validation history
```

Re-running collection resumes the same sample. Supply a new date for expired pending trips. Each successful duration is saved immediately. The local limit is 330 attempts per database month including failures. Use `--version` to target a specific imported version. Reports include trip errors as fractions, unreachable counts, road and hour breakdowns, held-out scores and calibration history. See [validation rules](specs/validation/logic.md).

## Ambulance coverage and shared settings

From `project/`, `docker compose up -d --build` applies migrations and fills in missing station and hospital records using existing local OSM extracts. A first installation still needs the initial data sync. For a deliberate refresh after editing a site list, run `docker compose exec -T api python -m sct.data.hospitals` and restart the worker with `docker compose restart worker`. The refresh replaces site checks and invalidates derived results for those versions. It preserves saved scenarios, individual crew settings and imported roads.

Run the client with `cd client && npm run dev -- --host 127.0.0.1` and open [the map](http://127.0.0.1:5173/). Select **Run a scenario**. Ambulance colours show the estimated chance of arrival by the selected limit. The second time beside the limit toggles between the two ambulance targets. Fire colours continue to represent response time. Click the colour scale to edit shared limits and cutoff in minutes. Click the current limit to make an undoable override for this scenario. The main ambulance KPI and recommendations use the primary limit.

In **Settings → Model**, expand a group, edit a row and press Apply. Model values are shared across users. Scenario overrides win. Existing calculations refresh after edits and old recommendations are marked stale. Data import checks take effect on the next import. Restart the sync service to pick up a changed weather polling interval. The theme, panel widths and outline visibility are local to the browser. Drag either inner panel edge or use arrow keys to resize. Double-click or press Home on a handle to reset it.

- `GET /api/v1/settings/model` returns the revision, effective base values and parameter schema. `PUT` accepts a partial object, for example `{"limit_s":{"fire":720},"cutoff":2400}`. Units on the wire are seconds. A null value restores a parameter's default. Hour weights are normalized on save. Invalid updates leave the revision unchanged.
- `GET /api/v1/hospitals` returns receiver locations, source, transport counts, shares, emergency flags and OSM differences. A missing count means unreported.
- Coverage jobs return `busy_share` and two `street_chance` dictionaries keyed by segment ID. Area jobs return the same two metrics as `chance_bps` in the existing little-endian uint16 grid, with 0–10,000 representing probabilities of 0–1. The outside marker stays unchanged. Inspection includes on-time probabilities and the 90th percentile. Dispatch includes the most frequent first route, arrival medians, shortage probability, perimeter and likely positions.

### Offline ambulance validation

Run from `project/` after the import. These checks use the Sofia data already in PostGIS.

```sh
docker compose exec -T api python -m sct.validation ambulance-report
docker compose exec -T api python -m sct.validation ambulance-calibrate
```

Calibration keeps a separate versioned history. The report uses the last improved trial for that version when present. Applying trial parameters to shared settings is a separate choice. See the [model assumptions, comparisons and limitations](research/ambulance-model.md#implementation-and-independent-checks-13-december-2026).
