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

4. **Running**: Docker Compose with five services: `db`, `api`, `worker`, `sync`, `tiles`. The same setup runs on any machine; where it is hosted is not part of the product.
5. **Map data flow**: street and building shapes come from the tiles service. A computed result is sent as a compact list of times keyed by street id, and the client colours the tiles with it. Shapes are not sent again for each scenario.
6. **Tests**: pytest (server), Vitest (client), Playwright (whole app in a browser).

## Examples
- The user changes the time to 17:00: the client sends a routing job, gets back `{street_id: time_s}` for every street, and recolours the map without reloading any tiles.

## Out of scope
- Where the server is hosted.

## Open questions
- 
