# Sofia performance, 13 December 2026

Local Docker Desktop, PostGIS 16 under amd64 emulation, Chromium 1280×800.
On a dedicated stack, stop the worker and run
`docker compose exec -T api python - < server/scripts/profile_worker.py`.
Run `npm run acceptance -- profile.spec` in client. Restore the worker afterwards.
Use a fresh data version or an uncached hour for the cold run. The two
nested run lines bracket process completion and job storage. Times below
are single observations in seconds, including scheduling noise.

## Before (4b2ece4)

| Request | Queue | Graph load / district build | Routing | Job write | Result HTTP | Response to map ready |
|---|---:|---:|---:|---:|---:|---:|
| Streets | .243 | 1.270 | .062 | .226 | .151 | .115 |
| Areas | .311 | warm | .066 | .014 | .050 | .328 |
| Block quarter preview | 2.082 | .591 | none | .002 | .039 | .153 |
| Streets after placement | 2.636 | .648 | .063 | .219 | .153 | concurrent |

Map ready uses the client's paint signal and MapLibre loaded state as a proxy.
Initial tile load and startup took 1.073 s. Zoom to 14 took .686 s.
The complete flow took 18.5 s. KPI work took 2.253 s initially and 2.370 s
after placement. Each repeated baseline spent .34 s deriving point times and
station IDs, although these KPIs use only times. Snapping took .775 s for
the areas grid and .910 s for people and buildings.

The worker slept up to one second between jobs, then displayed zero through
graph load. The areas job arrived before the preview and took 1.847 s.
The same district at 23.34, 42.676 was built four times (.724, .591, .648,
.566 s). P8-02 should prioritise the preview, coalesce requests and start
progress at claim. P8-03 should reuse district graphs, point and grid snaps,
and skip unused station assignments. Station-to-city tables would target
only a small fraction of the delay and change whenever roads change.
Warm repeat took 7.7 s. Across 36 tile requests the mean was 5.23 ms and maximum 8.31 ms.

## After P8

Repeat on version 2026-12-13 in an isolated database copy, with empty
result cache and a fresh profiling worker. Times in seconds. The API and
worker used the copy, tiles used the identical original OSM version.
The server test suite was running on the same host during this cold run.

| Request | Queue | Graph load / district build | Routing | Job write | Result HTTP | Response to map ready |
|---|---:|---:|---:|---:|---:|---:|
| Streets | .117 | 1.429 | .077 | .236 | .178 | .429 |
| Areas | .150 | warm | .077 | .018 | .051 | .594 |
| Block quarter preview | .047 | .760 | none | .003 | .117 | .237 |
| Streets after placement | 1.901 | reused | .066 | .248 | .172 | concurrent |

The last response arrived at 16.185 s versus 18.5 s before. Tile and startup
costs rose. Initial load was 2.535 s and zoom to 14 took 1.473 s. The mean
of 36 tile requests was 18.98 ms, maximum 39.58 ms. Grid snapping took .880 s
cold. These single-run timings include host contention and new map layers.

The preview waited 47 ms versus 2.082 s. District construction ran once
instead of four times. First KPIs fell from 2.253 to 1.411 s and post-placement
KPIs from 2.370 to 1.092 s. Initial people and building snaps took .806 s.
Baseline point evaluation took .036–.037 s versus .34 s. The worker now
compiles partial-edge and walk costs once per set of points, including
the targets of the 4,755 candidate sites. The uncached A9 job took 109.23 s
including the exact optimisation. The worker updates progress every 64
sites, then shows the solver phase until placement choices are ready.

### Coverage and gates

The previous Areas layer retained its last grid during a new request.
A late idle callback could paint an old grid after a change. The map now
hides obsolete grids and ignores superseded draws. Station symbols also
did not distinguish which service contributed to the active colour.
Only free crews of the selected service contribute. The test-town comparison
checks every street and cell against the minimum of the two single-station
runs. No routing union defect was found.

On imported Sofia at 01:00 on 13 December, clear weather, every station's
own 100 m cell was within its service limit. Ambulance times were 101–117 s
at the two ambulance sites, fire times 103–153 s at the eleven fire sites.
At f03 the ambulance time was 754 s and the fire time was 109 s. Switching
service legitimately changes sides of the limit at that location. The
original screenshot's exact scenario was unavailable.

A block quarter at 23.34, 42.676, rotation zero, had 24 connected gates of
25. A separate PostGIS nearest-distance check in EPSG:32634 measured
0.6–167.5 m for connected gates and 246.8 m for the remaining one. The
200 m rule explains the gap. A site with few roads can miss many gates.
The original 25-miss placement had no coordinates on the board.

### Warm repeat and interaction budget

The warm repeat after A1–A13 took 10.629 s to the last response, compared
with 7.7 s in the earlier build. Startup took 2.299 s and the zoom took
1.366 s. The mean of 36 tile requests was 15.87 ms and the slowest took
29.96 ms. All seven jobs hit the result cache. Queue waits ranged from
49 to 123 ms, and the two coverage jobs each spent under 0.29 s in the
worker including storage. The district preview spent 49 ms in the queue
and 3 ms in the worker. The cold run and the preview queue improved.
The full warm browser flow was slower in this sample. Rendering,
browser scheduling and tile load remain worth measuring separately.

In Chromium with jobs deliberately held in progress, the longest observed
interval from the captured input event to both visible DOM updates was
6 ms. The eleven checks included Run, service, view, time, weather,
placement of a station, a crew edit, incident, works, district and
recommendation. This measures the acknowledgement in the document.
It excludes display refresh and server completion.

The final repeat on the released layout took 8.706 s to the last response.
Startup took 1.785 s and the zoom took 1.303 s. The mean of 36 tile
requests was 16.42 ms and the slowest took 28.42 ms. Both warm repeats
exceeded the earlier 7.7 s observation, despite shorter district waits.

## P9 sampled ambulance model

On the isolated 2026-12-13 Sofia copy, clear Monday 08:00, the model ran 500 snapshots with 30 on-duty crews, four bases, 17 receiving sites and 200 stratified address draws. A single worker loaded the graph in 1.315 s. Computing the first run took 1.615 s, projecting population and building targets took 0.861 s and aggregating KPIs took 0.175 s. The same calls with warm tables took 0.304, 0.121 and 0.157 s. These measurements exclude encoding, job persistence, HTTP and map drawing. The estimated busy share was 38.13%. Expected reach was 38.7% at eight minutes and 87.8% at fifteen.

A9 on the imported network (Sunday 21:00 live conditions) took 14.339 s from enqueue to storage for two added ambulance bases. It evaluated the 28 pairs of eight shortlisted sites, then nearby real alternatives. The optimiser and the final recomputation both gave 39.2% expected reach against 30.3% before. The earlier exact station-only A9 run measured a different objective. The P9 search bounds the number of joint evaluations and reports a shortlist rather than claiming citywide optimality. Times are local observations, with no guarantee for other hardware or different requests.
