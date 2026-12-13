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
