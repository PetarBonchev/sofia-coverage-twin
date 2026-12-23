# data-sync/data — Loading and refreshing data

## Dependencies
- core/data/sources

## Input
- The sources in core/data/sources.

## Output
- Stored data for every source, with data versions.

## Rules
### Per source

| Source | How | How often |
|---|---|---|
| OpenStreetMap (roads, nodes, buildings, stations, hospitals, land use, parking) | Geofabrik extract for Bulgaria, cut to Sofia Municipality | weekly |
| Station check | list of the services' stations kept in the repo; differences from OSM are reported | every OSM sync |
| GHS-POP, ENACT-POP | file download | once |
| NSI census 2021, Sofiaplan district borders | file download | once |
| TomTom congestion (7 × 24) | table entered by hand into the repo | once a year |
| Open-Meteo | API (see weather/data) | every 6 h |
| Bus position archive | file outside the repo, validation only (validation/logic) | per run |

1. "Once" sources are loaded at install and reloaded only by hand.

### Versions
2. Every OSM sync creates a new data version. A data version is the set of all stored data at that moment.
   - A version is used only when everything in it is loaded and checked. A load that stops half way leaves no version, and the last good data stays (rule 6).
3. The last `keep_weeks` (parameter, default 8) weekly versions are kept.
4. A version used by a saved scenario is kept regardless of age.
5. If a link needs a version that is gone, the OSM data for that date is downloaded again. If that fails, the newest version is used and the user is told: data from that date is no longer available and results may differ.

### Failures and provenance
6. If a sync fails, the last good data stays, and the UI shows a warning with the age of the data.
7. Every stored value records its source and the time it was fetched.

## Examples
- Weekly sync fails → previous week's data is used; UI: "road data is 9 days old".

## Out of scope
- Live traffic.
- Editing OSM.

## Open questions
- none
