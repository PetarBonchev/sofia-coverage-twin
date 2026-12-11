# Population data

Once-only sources (data-sync/data), clipped to Sofia (lon 22.95–23.75, lat 42.45–42.92) by `scripts/fetch_population.py`.

- `ghs_pop_2020_100m.csv`: GHS-POP R2023A, epoch 2020, 100 m, Mollweide (ESRI:54009), tile R4_C20, from `https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/`. Cell centres and residents, cells with people only. Fetched 2026-12-11. 2020 is the epoch nearest the 2021 census.
- `enact_pop_2011_1km.csv`: ENACT-POP R2020A (2011), 1 km, EPSG:3035, day (`dMM`) and night (`nMM`) population per month, from `https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/ENACT/ENACT_POP_2011_EU28_R2020A/`. Fetched 2026-12-11.

Only the day counts (`dMM`) are used: the day ratio is the day count over the scaled residents in the cell (core/data/population rule 3, Q5). The night counts (`nMM`) stay in the file for reference.
