# core/stack — Technology stack

## Dependencies
- core/api/conventions

## Input
- None.

## Output
- The tools every part is built with, and how the parts run together.

## Rules
1. **Shape**: a server that runs all the time and keeps the data in sync, and a client that runs in the browser with nothing to install. The client talks to the server only through the API.
2. **Server** (Python)

   | Need | Tool |
   |---|---|
   | Data, data versions, scenarios, jobs | PostgreSQL with PostGIS |
   | Reading OSM extracts | pyosmium |
   | Geo processing | GeoPandas, Shapely 2, pyproj, rasterio |
   | Routing (shortest times) | SciPy `scipy.sparse.csgraph` Dijkstra |
   | Recommend (exact optimisation) | PuLP with the HiGHS solver |
   | API (OGC API Features and Processes) | pygeoapi |
   | Long work | a worker that takes jobs from a jobs table in PostgreSQL |
   | Sync schedule | APScheduler |
   | Vector tiles for the map | Martin, reading PostGIS |
   | PDF export | WeasyPrint |

3. **Client**

   | Need | Tool |
   |---|---|
   | Language and build | TypeScript, Vite |
   | UI | React |
   | Map and 3D view | MapLibre GL JS |
   | Charts | ECharts |
   | Translations | i18next |
   | Fonts | Inter, JetBrains Mono, served by the app |

4. **Running**: Docker Compose with five services: `db`, `api`, `worker`, `sync`, `tiles`. The same setup runs on any machine; each copy runs on one machine for its user; hosting it for others is not part of the product. `tiles` starts once `api` is healthy: it lists the tables only when it starts, and the API's migrations create them.
5. **Map data flow**: street and building shapes come from the tiles service. A computed result is sent as a compact list of times keyed by street id, and the client colours the tiles with it. Shapes are not sent again for each scenario.
   Readings (P4-01): Martin serves the functions `streets` and `buildings` at `/{source}/{z}/{x}/{y}` (layer names the same; street features keep the segment id so the client can colour them by id); `?data_version=` picks a version, default the newest. The data collections (`streets`, `buildings`, `stations`, `population`, `districts`, `ideal_points`, `real_spots`, `presets`) are OGC API Features under `/api/v1/collections`, with the same `?data_version=` rule and `bbox`.
6. **Worker memory**: the worker keeps the road graph of the current data version in memory and reloads it only when the data version changes.
7. **Result cache**: a result is stored under a hash of the scenario and the data version; the same scenario on the same data returns the stored result without recalculating.
   - Include resolved weather and crew overrides for dependent calculations. Cache population bands per version. Store the last grid snaps by cell size and walk radius, base population and building snaps by walk radius, and one district graph by ordered additions and gate radius. Reloading a data version releases these in-memory tables.
   - The last 4 calculated scenarios and the KPIs of the last 64 stay in memory (starting values: the scenario, its baseline and both sides of a comparison; every variant one recommendation tries), so the jobs that follow a coverage run do not calculate it again.
   - Interactive requests share matching unfinished jobs. Each tab sends increasing revisions per process. Supersede obsolete jobs when their last viewer leaves. Claim district previews first, publish progress on claim, and keep a final step for storage. Start the worker and scheduler after API migrations.
8. **Secrets** (the Routes API key) live only in the server's `.env`, which git ignores; the repo has `.env.example` with names and no values.
9. **Tests**: pytest (server), Vitest (client), Playwright (whole app in a browser).

## Examples
- The user changes the time to 17:00: the client sends a routing job, gets back `{street_id: time_s}` for every street, and recolours the map without reloading any tiles.

## Out of scope
- Where the server is hosted.

## Open questions
- 

## Interactive queue

The browser sends a tab ID and increasing revision alongside inputs. Each
process follows the newest revision per tab. Concurrent equal inputs on the
same version share a job. Another tab or an anonymous request keeps shared
work alive. The last departing viewer supersedes unfinished work (failed
with code `superseded`), checked on progress and completion. Live runs and
exports are independent. District previews go first, then FIFO. Claim
starts at 3%, routing ends at 80%, storage starts at 95%. Queued means
waiting for a worker. Only completed output reaches 100%.

A job whose worker stopped goes back to the queue once; the second time it
fails (`internal_error`), so a job that kills the worker cannot loop. The
worker holds a database lock per running job, and a running job without its
lock is one whose worker is gone. All other waiting jobs run between the
hours of a live run. Finished jobs, their files and stored results are
deleted after 7 days (starting value: a tab left open over a weekend can
still export).
