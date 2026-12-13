# Research: default parameter values

Researched 2026-12-11 for the specs in `specs/`. One section per item. Each value has a unit, a source and a confidence: **high**, **medium** or **low**. "Estimate" means no direct source exists; the reasoning is given. All values are starting points for `validation/logic` calibration.

Sources used more than once:

- **[ZDvP]** Закон за движението по пътищата (current text, amendments up to ДВ бр. 51/2026), lex.bg: https://lex.bg/laws/ldoc/2134649345
- **[TT]** TomTom Traffic Index, Sofia, 2025 data: https://www.tomtom.com/traffic-index/sofia-traffic/. The page has the data embedded in its JSON: `weekHour` (7 × 24), `monthly`, `am`/`pm` peaks, `worstDay` hourly, and the 2024 figures. There are two areas: `metro` and `center`.
- **[PRI]** Priesmeier et al., "Calculating Average Driving Speeds of Emergency Vehicles by Road Type based on Emergency Call Data", ISCRAM 2026 (WiP). Data: 97,834 ambulance dispatches, 2023, a large German city. https://ojs.iscram.org/index.php/Proceedings/article/download/238/187/1697
- **[ABE]** Aberle, "Towards Building a Navigation Profile for Emergency Response Vehicles by Analyzing Incident Callout Data", ISCRAM 2026 (WiP), Freiburg fire service. https://ojs.iscram.org/index.php/Proceedings/article/download/205/258/2185
- **[WOE]** Woelki, Nippold, Ruppe, "Analysing velocity data for emergency cars at urban crossroads", WIT Trans. Built Env. 150 (2015), doi:10.2495/DMAN150201. https://www.witpress.com/Secure/elibrary/papers/DMAN15/DMAN15020FU1.pdf
- **[PAP]** Pappinen & Nordquist, "Driving Speeds in Urgent and Non-Urgent Ambulance Missions during Normal and Reduced Winter Speed Limit Periods", Nursing Reports 12(1):6, 2022. https://www.mdpi.com/2039-4403/12/1/6
- **[FHWA]** FHWA-HRT-04-131, "Identifying and Assessing Key Weather-Related Parameters and Their Impacts on Traffic Operations Using Simulation", 2004. https://www.fhwa.dot.gov/publications/research/operations/its/04131/01thru04.cfm
- **[OM]** Open-Meteo docs: forecast https://open-meteo.com/en/docs, archive https://open-meteo.com/en/docs/historical-weather-api

---

## 1. Base speed per road type (`core/logic/travel-time/base-speed`)

**Legal limits [ZDvP].** These are high-confidence facts:
- чл. 21(1), category B (car): settlement 50, outside a settlement 90, expressway 120, motorway 140 km/h.
- Categories C/CE (heavy fire trucks): 50 / 80 / 90 / 90 km/h. C1, D and the other categories in that row: 50 / 80 / 100 / 100 km/h.
- чл. 62: living zone (жилищна зона, OSM `living_street`) max 20 km/h.
- чл. 62а: "Зона 30" at 30 km/h, in force since 07.09.2025.
- чл. 92(1): with a special regime (чл. 91: blue light + siren), a driver may:
  - pass a red signal after slowing enough to do so safely (т.1);
  - exceed the limit "as far as it endangers no one's life or property" (т.2);
  - ignore the set direction of travel and turning rules (т.3). This is the legal basis for `contraflow`.

**Measured emergency speeds by OSM type.** [PRI] Table 4 gives ambulance speeds in km/h for the whole day, and for 6 am–midnight in brackets:
- motorway 76.9 (82.9)
- trunk 49.8 (45.7)
- primary 43.3 (46.2)
- secondary 39.1 (39.9)
- tertiary 34.1 (35.6)
- residential 23.5 (23.7)
- other (service + living_street + unclassified) 20.8 (22.1)

[ABE] gives Freiburg fire-service medians in km/h: trunk 41.2, primary 34.3, secondary 35.6, tertiary 37.1, residential 34.3. Its fitted profile uses 74 / 35 / 40 / 24 / 32 (trunk / primary / secondary–tertiary / residential / other).

**Free-flow check for Sofia [TT].** Average free-flow speed over the network is 38.4 km/h (`metro`) and 32.7 km/h (`center`). This is for normal cars, all road types, and includes stops at junctions.

**Key finding.** The spec multiplies base speed by `overspeed` (1.2). If the base speed equals the legal limit, a residential street gives 50 × 1.2 = 60 km/h. Measured emergency speeds on residential streets are 23–34 km/h. So the defaults below are typical free-flow speeds of a normal car, not legal limits. Multiplied by 1.2 and reduced by node delays, they land near the measured emergency speeds. For a normal car (validation mode) they land near TomTom's 38 km/h.

| road_type | default km/h | reasoning / source | confidence |
|---|---|---|---|
| motorway | 100 | Legal 140 [ZDvP], but the motorway stubs inside the municipality (A1, A2, A6 ends) are mostly signed lower. With ×1.2 this gives 120; [PRI] measured 77–83 incl. ramps. Usually tagged in OSM anyway. | medium-low (estimate) |
| trunk | 70 | Ring road / expressway-like roads, mostly signed 60–90. ×1.2 = 84 (minus node delays); [PRI] 50, [ABE] 41–74. | low (estimate) |
| primary | 50 | Legal urban 50 [ZDvP]. ×1.2 = 60, minus signals → about 45, close to [PRI] 43–47. | medium |
| secondary | 45 | [PRI] 39–40 for emergency → 45 for a normal car before node delays. | medium-low |
| tertiary | 40 | [PRI] 34–36, [ABE] 37. | medium-low |
| residential | 30 | [PRI] 23.5, [ABE] 24–34; parked cars, narrow streets; Zone 30 (чл. 62а). | medium-low |
| service | 15 | [PRI] uses 15 (author-defined). | low |
| other | 25 | [PRI] "other" 21, [ABE] "other" 32. `living_street` is legally 20 [ZDvP чл. 62] and could get its own row. | low |

**How OSM `maxspeed` should relate** (a recommendation; the spec is not changed):
- `maxspeed` is a legal cap, not a driving speed. Rule 1 ("use `speed_limit_kmh` if set") would give tagged residential streets 50 → 60 km/h with overspeed. Options:
  - (a) base = `min(maxspeed, default[road_type])`;
  - (b) keep rule 1 only for motorway/trunk/primary.
  - Option (a) is simplest and consistent with [PRI], which uses limits only as relative weights and notes they are "unsuitable for a direct travel-time calculation".
- Bulgarian OSM `maxspeed` may hold implicit values: `BG:urban` = 50, `BG:rural` = 90, `BG:trunk` (expressway) = 120, `BG:motorway` = 140, `BG:living_street` = 20. Values with `mph`, `none` or `signals` also occur. Source: OSM wiki Default speed limits, https://wiki.openstreetmap.org/wiki/Default_speed_limits. Parsing must handle these forms.
- OSM coverage of `maxspeed` in Sofia was not measured: the Overpass API refused the query. [PRI] reports about 40% coverage in its German city.

## 2. Node delays for an emergency vehicle (`core/logic/travel-time/intersections`)

Basis is [WOE] Table 1: GPS profiles at three busy inner-city signalised junctions, Brunswick.
- With blue light + siren, vehicles slow to about **27 km/h** at the stop line (approach intercept 26.6 km/h, leave 27.3 km/h). They decelerate at about 1.17 m/s² and accelerate at about 0.92 m/s².
- Without signals (normal traffic), they slow to about 7–10 km/h, with many stand-stills.

Kinematics: cruise 50–60 km/h → 27 km/h → cruise gives a lost time of **≈3 s (from 50 km/h) to ≈5 s (from 60 km/h)** per signalised junction. Bulgarian law requires slowing at a red light (ZDvP чл. 92(1) т.1).

| node_type | delay s | reasoning / source | confidence |
|---|---|---|---|
| traffic_signals | 5 | Kinematics from [WOE], cruise 60 km/h (50 × 1.2). Queues at peak hours are already in time-of-day. | medium |
| roundabout | 6 | Estimate. Vehicles must slow to about 20–25 km/h on a curved path plus extra path length. Slower than a straight signalised pass in [WOE] ([WOE] left turns: 11.7 km/h without priority). | low (estimate) |
| crossing | 1 | Estimate. Unsignalised zebra: a brief slowdown only if pedestrians are present. | low (estimate) |
| intersection | 2 | Estimate. Unsignalised junction: slowing to about 35–40 km/h to check cross traffic, about half the signalised loss. | low (estimate) |
| none | 0 | spec | — |

Notes:
- `intersection` nodes are very frequent in residential grids, so even 2 s adds up. Calibrate this value first.
- **Possible spec issue:** `validation/logic` compares a normal car with overspeed = 1 and bonus = 1, but node delays stay at emergency values. A normal car at a signal loses much more. With the HCM uniform-delay term d1 = 0.5·C·(1 − g/C)² / (1 − X·g/C) and typical C = 90 s, g/C = 0.45, X = 0.8, it is about **20 s**; HCM LOS C is 20–35 s. Calibrating node delays against car trips would therefore push them far above emergency values. The team may want separate node delays for "normal car" and "emergency" modes, or freeze node delays during calibration. Source for the HCM delay formula: Highway Capacity Manual, 6th ed., TRB 2016, Ch. 19 (no free online copy; standard formula).

## 3. Time of day (`core/logic/travel-time/time-of-day`)

### 3a. `city_congestion` (7 × 24)

**What TomTom publishes openly.** The public Sofia page [TT] embeds the full **typical-week table (`weekHour`, 168 values, 2025)** for two areas. It also has monthly averages, the AM/PM peaks, the worst day (2025-10-02, hourly) and the same figures for 2024. The data is free to view; there is no download button and no stated licence for reuse. Cite TomTom and check the terms before publishing the table.

| figure (2025) | `metro` | `center` |
|---|---|---|
| average congestion | 43% | 47% (headline figure) |
| AM peak (08:00) | 70.4% | 73.4% |
| PM peak (17:00) | 83.1% | 85.5% |
| average speed / free-flow speed | 26.8 / 38.4 km/h | 22.2 / 32.7 km/h |
| 2024 average congestion | 42.8% | 47.5% |

Recommendation: use **`metro`**. The model covers all of Sofia Municipality, and `metro` is the wider area. Values are congestion / 100 (extra travel time over free flow). Hour h is the hour starting at h:00 local time. Confidence: **high** for the data itself, **medium** that it fits the model's whole-city use.

Before using the table:
- The annual 43% is weighted by distance driven; the plain mean of the 168 cells is 30%. This is expected.
- The table already includes July and August. To make `normal = 1.0` match non-summer months, multiply the table by **1.04** (see 3b). Optional; it is a small correction.

`city_congestion`, TomTom `metro`, 2025:

| day | 00 | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mon | 0.09 | 0.08 | 0.09 | 0.09 | 0.08 | 0.09 | 0.14 | 0.49 | 0.73 | 0.53 | 0.40 | 0.41 | 0.45 | 0.45 | 0.44 | 0.42 | 0.51 | 0.77 | 0.63 | 0.33 | 0.21 | 0.17 | 0.14 | 0.12 |
| tue | 0.09 | 0.09 | 0.10 | 0.11 | 0.10 | 0.09 | 0.15 | 0.50 | 0.75 | 0.57 | 0.44 | 0.44 | 0.48 | 0.49 | 0.48 | 0.46 | 0.57 | 0.85 | 0.70 | 0.38 | 0.23 | 0.18 | 0.15 | 0.12 |
| wed | 0.09 | 0.09 | 0.10 | 0.11 | 0.09 | 0.09 | 0.14 | 0.50 | 0.73 | 0.55 | 0.44 | 0.43 | 0.47 | 0.49 | 0.47 | 0.46 | 0.57 | 0.86 | 0.71 | 0.40 | 0.24 | 0.18 | 0.16 | 0.12 |
| thu | 0.09 | 0.09 | 0.10 | 0.11 | 0.09 | 0.09 | 0.14 | 0.48 | 0.70 | 0.52 | 0.43 | 0.44 | 0.48 | 0.50 | 0.49 | 0.47 | 0.59 | 0.87 | 0.72 | 0.41 | 0.24 | 0.18 | 0.16 | 0.13 |
| fri | 0.10 | 0.09 | 0.09 | 0.09 | 0.08 | 0.08 | 0.14 | 0.44 | 0.59 | 0.45 | 0.43 | 0.47 | 0.53 | 0.57 | 0.56 | 0.54 | 0.62 | 0.79 | 0.60 | 0.36 | 0.24 | 0.19 | 0.17 | 0.15 |
| sat | 0.12 | 0.10 | 0.10 | 0.09 | 0.08 | 0.08 | 0.09 | 0.12 | 0.15 | 0.22 | 0.30 | 0.35 | 0.39 | 0.40 | 0.35 | 0.29 | 0.28 | 0.28 | 0.27 | 0.24 | 0.20 | 0.17 | 0.16 | 0.14 |
| sun | 0.11 | 0.10 | 0.09 | 0.08 | 0.07 | 0.07 | 0.08 | 0.09 | 0.11 | 0.14 | 0.18 | 0.22 | 0.26 | 0.28 | 0.26 | 0.25 | 0.27 | 0.28 | 0.27 | 0.22 | 0.18 | 0.16 | 0.14 | 0.11 |

For reference, TomTom `center`, 2025:

| day | 00 | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mon | 0.08 | 0.07 | 0.08 | 0.08 | 0.07 | 0.07 | 0.14 | 0.54 | 0.77 | 0.62 | 0.48 | 0.47 | 0.51 | 0.52 | 0.51 | 0.48 | 0.55 | 0.80 | 0.65 | 0.36 | 0.22 | 0.18 | 0.15 | 0.11 |
| tue | 0.08 | 0.08 | 0.09 | 0.11 | 0.09 | 0.08 | 0.15 | 0.55 | 0.77 | 0.63 | 0.51 | 0.50 | 0.55 | 0.58 | 0.56 | 0.52 | 0.60 | 0.86 | 0.72 | 0.41 | 0.24 | 0.19 | 0.15 | 0.12 |
| wed | 0.08 | 0.08 | 0.09 | 0.10 | 0.08 | 0.08 | 0.14 | 0.54 | 0.76 | 0.62 | 0.51 | 0.51 | 0.54 | 0.57 | 0.55 | 0.53 | 0.61 | 0.88 | 0.73 | 0.44 | 0.26 | 0.19 | 0.16 | 0.12 |
| thu | 0.08 | 0.08 | 0.09 | 0.10 | 0.08 | 0.08 | 0.14 | 0.52 | 0.73 | 0.59 | 0.51 | 0.51 | 0.56 | 0.59 | 0.57 | 0.54 | 0.63 | 0.89 | 0.75 | 0.45 | 0.27 | 0.20 | 0.17 | 0.14 |
| fri | 0.09 | 0.08 | 0.08 | 0.08 | 0.07 | 0.07 | 0.14 | 0.49 | 0.63 | 0.52 | 0.51 | 0.55 | 0.61 | 0.66 | 0.65 | 0.61 | 0.65 | 0.83 | 0.66 | 0.41 | 0.27 | 0.22 | 0.19 | 0.16 |
| sat | 0.12 | 0.10 | 0.09 | 0.08 | 0.07 | 0.07 | 0.09 | 0.12 | 0.17 | 0.24 | 0.35 | 0.39 | 0.44 | 0.46 | 0.40 | 0.34 | 0.32 | 0.31 | 0.32 | 0.28 | 0.23 | 0.20 | 0.18 | 0.16 |
| sun | 0.12 | 0.10 | 0.08 | 0.08 | 0.06 | 0.06 | 0.07 | 0.09 | 0.12 | 0.16 | 0.22 | 0.26 | 0.31 | 0.33 | 0.31 | 0.30 | 0.31 | 0.31 | 0.30 | 0.25 | 0.20 | 0.17 | 0.15 | 0.12 |

Note: night values (about 0.08) are above 0 because TomTom's free flow is the fastest travel time observed, not the legal limit.

### 3b. `season_factor` and date ranges

TomTom monthly congestion, `metro`, 2025, in %: Jan 40.7, Feb 41.5, Mar 43.4, Apr 44.8, May 43.2, Jun 37.0, **Jul 31.3, Aug 29.8**, Sep 43.2, Oct 53.1, Nov 51.5, Dec 48.1. 2024 had the same shape (Jul 31.7, Aug 31.3).

School dates: MON order РД09-3345/31.08.2026 sets the 2026/27 calendar. Christmas break is **24.12.2026–03.01.2027** incl.; the last school day for grades VII–XI is 02.07.2027. Source: https://prepodavame.bg/wp-content/uploads/2026/08/4-zapoved_grafik-na-uchebno-vreme-2026-2027-31082026.pdf. The school year starts on 15 September.

| season | factor | date range | reasoning / source | confidence |
|---|---|---|---|---|
| normal | 1.0 | rest of year | spec | — |
| summer | **0.68** | 1 Jul – 31 Aug | Mean of Jul+Aug (30.6) ÷ mean of the other 10 months (44.7) [TT]. June (37.0) is in between; Sept is normal. | high (data), medium (range) |
| winter_holidays | **0.75** | 24 Dec – 3 Jan (MON Christmas break; adjust yearly) | Estimate. TomTom gives no daily data except the worst day. Solving Dec (48.1) = 23 normal days + 8 holiday days gives 0.63–0.86 of normal, depending on how busy the pre-Christmas weeks are (Nov level 51.5 → 0.86; 55 → 0.63). Midpoint 0.75. | low (estimate) |

Possible refinement (not a spec decision): monthly factors, Oct–Nov ≈ 1.17 and Jan–Feb ≈ 0.92 of normal, fit TomTom better than three seasons.

### 3c. `road_weight`

TomTom gives no per-road-type figures for Sofia. Its `nonHighways` subset is identical to `all`. So these are estimates, with the constraint that the **average weight over vehicle-km must be ≈ 1.0**; otherwise the city-wide TomTom level is not reproduced. Congestion in cities concentrates on arterials and bottlenecks ([PRI] discussion: "traffic jams are often limited to arterial roads and bottlenecks").

| road_type | road_weight | confidence |
|---|---|---|
| motorway | 0.8 (stubs on the city edge; inbound queues at the ring road) | low (estimate) |
| trunk | 1.2 (ring road, Tsarigradsko-type) | low (estimate) |
| primary | 1.2 | low (estimate) |
| secondary | 1.0 | low (estimate) |
| tertiary | 0.8 | low (estimate) |
| residential | 0.4 | low (estimate) |
| service | 0.2 | low (estimate) |
| other | 0.5 | low (estimate) |

These are the main candidates for calibration against the Google sample at 08:00 and 17:30.

## 4. Weather (`core/logic/travel-time/weather`, `weather/data`)

### 4a. Speed factors

Evidence:
- [FHWA] (Perrin et al., urban arterial, Salt Lake City): free-flow speed −10% on wet pavement, −25% wet and slushy, −30% slushy wheel paths. Start-up lost time +25% in severe snow.
- [FHWA] (May, freeways): −8% light rain or snow, −17% heavy rain, up to −40% heavy snow.
- [FHWA] (Kyte et al.): visibility < 0.28 km gives −15% free-flow speed.
- A summary by FHWA's Road Weather Management Program (https://ops.fhwa.dot.gov/weather/roadimpact.htm) gives: light rain −2 to −13%, heavy rain −6 to −17%, snow −5 to −64%, low visibility −10 to −12%.
- HCM 2016 freeway adjustments, as cited in https://doi.org/10.3390/su14094985: rain −4.4 / −7.3 / −10.6% (light / moderate / heavy).
- Lupa et al. 2023 (follow-up of GeoInformatica 25:775, 2021): ambulance speeds in Lesser Poland stay "relatively constant" regardless of weather and season. So emergency vehicles may be less affected than general traffic.

| condition | factor | reasoning | confidence |
|---|---|---|---|
| clear | 1.0 | spec | — |
| rain | **0.92** | arterial wet −10%, freeway light rain −4 to −8% | medium |
| heavy_rain | **0.85** | −11 to −17% | medium |
| snow | **0.75** | arterial wet/slushy −25%, slush −30%; Sofia clears main roads | medium-low |
| ice | **0.70** | Worst arterial class (−30%), plus start-up loss; no direct ice data | low (estimate) |
| fog | **0.90** | −10 to −15% at very low visibility; urban speeds are already low | low-medium |

### 4b. Thresholds (Open-Meteo units)

Open-Meteo variables [OM]:
- `temperature_2m` °C (instant)
- `precipitation` mm, sum of the preceding hour
- `snowfall` cm, sum of the preceding hour
- **`snow_depth` in metres** (instant). The spec says cm: convert.
- `visibility` m (instant; maximum about 24 km)
- `weather_code` WMO (45/48 = fog)

**Gap:** the **archive API (ERA5 / ERA5-Land / IFS) has no `visibility`**, so `fog` can never trigger for past hours. Options: (1) use `weather_code` 45/48 from the archive for fog; or (2) use the Historical Forecast API, which stores model forecasts: https://open-meteo.com/en/docs/historical-forecast-api.

**Elevation caution:** a coarse grid cell for central Sofia can include Vitosha slopes, which inflates `snow_depth`. Pass `&elevation=550` (Sofia centre about 550 m) so Open-Meteo applies its altitude correction.

| threshold | value | unit | reasoning / source | confidence |
|---|---|---|---|---|
| `rain_min` | 0.5 | mm/h | Estimate. Above drizzle (Open-Meteo resolution 0.1 mm); enough for wet pavement. | low-medium |
| `heavy_rain_min` | 7.6 | mm/h | AMS Glossary "rain": heavy > 0.76 cm/h; light ≤ 0.25 cm/h, moderate 0.26–0.76 cm/h. https://glossary.ametsoc.org/w/index.php?curid=4721 | high (definition) |
| `snow_depth_min` | 0.02 | m (= 2 cm) | Estimate. Below about 2 cm, roads are cleared or melt quickly. Grid snow depth ≠ road snow. | low |
| `ice_temp_max` | 0 | °C | Freezing point. Road surfaces can freeze at air +1 °C on clear nights; use 1 °C if ice is under-detected. | medium |
| `ice_lookback` | 12 | h | Estimate. Water from the last half-day can refreeze overnight. | low |
| `ice_precip_min` | 0.5 | mm (sum over lookback) | Estimate; same order as `rain_min`. | low |
| `fog_visibility_max` | 1000 | m | WMO definition of fog: visibility < 1 km (WMO International Cloud Atlas, "Fog", https://cloudatlas.wmo.int/en/fog.html; URL and wording from memory, not fetched). Speed effects are measured mainly below about 300 m; use 300 if fog shows up too often. | high (definition), low (effect) |

## 5. Street works (`core/logic/travel-time/works`)

| parameter | value | reasoning | confidence |
|---|---|---|---|
| `partial_works_factor` | **0.6** (range 0.4–0.8) | Estimate. Partial works in Sofia usually mean a lane closed with a temporary limit of 30–40 km/h on a 50 km/h street. 30/50 = 0.6; 40/50 = 0.8; queues at the narrowing push it lower. Emergency vehicles cannot use a free opposite lane when the carriageway is narrowed. The starting guess of 0.5 is within the range. No source with measured urban work-zone speeds for Bulgaria was found. | low (estimate) |

## 6. Other "research" defaults (`segment-time`, `snapping`)

| parameter | spec default | recommended | reasoning / source | confidence |
|---|---|---|---|---|
| `overspeed` | 1.2 | **1.2** (confirm) | [PAP] (Finland, urgent A-missions, moving speeds): on 40 km/h roads mean 45.4 (×1.14); 50 → 67.6 (×1.35); 60 → 85.8 (×1.43); but 30 → 26.9 (×0.90). Non-urgent on 50 roads: 46.6, so urgent/non-urgent ≈ 1.45. Legal basis: ZDvP чл. 92(1) т.2. 1.2 is a conservative average; small streets are below the limit, which the lower base speeds in §1 handle. | medium |
| `emergency_bonus` | 1.0 | **1.7** (range 1.5–2.0) | [PRI]: rush-hour ambulance speeds are not lower than other daytime speeds ("traffic appears to have only a little impact"). [ABE] Freiburg: peak 33.4 vs midday 35.6 km/h (−6%). Lupa et al. 2021 (GeoInformatica 25:775–798, doi:10.1007/s10707-021-00447-w), as cited by [PRI] and [ABE]: lights-and-sirens trips are 56% faster than normal driving. In this model, full cancelling of the Sofia PM peak (congestion 0.87) needs bonus ≥ 1.87; a small residual slowdown, as in [ABE], gives about 1.7. Not calibratable from car trips (validation/logic, out of scope). | medium-low |
| `contraflow_factor` | 0.5 | **0.5** (keep) | Legal under ZDvP чл. 92(1) т.3. Schuhmann & Lienkamp 2025 (Munich fire trucks, cited in [ABE]) find that driving against the direction of travel is avoided; no numeric speed found. | low (estimate) |
| `walk_speed` | 5 km/h | **4.5 km/h** | Normal walking about 1.2–1.4 m/s (4.3–5.0 km/h); HCM uses 4.0 ft/s (1.22 m/s = 4.4 km/h) as the default pedestrian speed (from memory, not fetched). Crews carry equipment, and the straight line underestimates the real path, so use the lower end. 5 km/h is defensible if speed is preferred. | medium |
| `max_walk` | 750 m | keep | not researched (spec does not mark it) | — |

## 7. `hour_curve` (`core/data/population`)

ENACT-POP "daytime" is the population during a **typical working day** (workers and students at their place of work or study). Night-time is residents at home. The grids show "maximum population density at day- and night-time" (JRC ENACT 2011 report, https://publications.jrc.ec.europa.eu/repository/bitstream/JRC119548/enact_r2020a.pdf). So `hour_curve` = share of commuters already at their day location.

Shape: from Sofia commute timing in [TT] (AM peak 08:00, shoulder 07 and 09; PM peak 17:00, still high at 18, falling by 19–20) and typical Bulgarian working hours (8 h/day; offices about 09:00–17:30, industry and schools start 07:30–08:00).

| hour | 00–06 | 07 | 08 | 09 | 10–15 | 16 | 17 | 18 | 19 | 20 | 21–23 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| hour_curve | 0 | 0.25 | 0.6 | 0.9 | 1.0 | 0.9 | 0.6 | 0.3 | 0.15 | 0.05 | 0 |

Confidence: **low-medium (estimate)**. It matches the spec's starting idea, smoothed by TomTom peaks. Possible refinement: NSI / Eurostat HETUS time-use survey, Bulgaria 2009/10 (share of persons at work by time of day). Not retrieved here.

## 8. Future-district preset criteria (`future-district/data`, rule 3)

All criteria are **estimates** (low confidence). They are built from:
- Eurostat degree of urbanisation (DEGURBA): urban centre cell ≥ 1,500 inh/km², urban cluster ≥ 300 inh/km². This is a high-confidence definition. Source: Eurostat, *Applying the Degree of Urbanisation*, 2021 ed., https://ec.europa.eu/eurostat/web/products-manuals-and-guidelines/-/ks-02-20-499 (URL from memory, not fetched)
- Sofia figures: Lyulin district 122,590 residents on 2,200 ha ≈ **5,600/km²** district average, including non-built land (sofia-fire.bg, 09 РСПБЗН page). Panel estates on a 1 km grid are therefore much denser.

Floor area = footprint × `building:levels`. Use type defaults when levels are missing: house 2, apartments 6, other 1–2. Floor-area shares by OSM `building`:
- residential = apartments / residential / house / detached / semidetached_house / terrace / dormitory
- office = office / commercial
- industrial = industrial / warehouse / manufacture
- retail = retail / supermarket

Many Sofia buildings are `building=yes`. Require that tagged buildings cover at least 50% of the floor area in the square, or treat `yes` as residential only inside residential land use.

| # | type | residents/km² | floor-area shares | height (median levels) | other |
|---|---|---|---|---|---|
| 1 | block_district (L) | ≥ 10,000 | residential ≥ 70% | ≥ 8 | ≥ 30 apartment buildings |
| 2 | block_quarter (M) | ≥ 12,000 | residential ≥ 75% | ≥ 8 | — |
| 3 | new_complex (M) | 4,000–12,000 | residential ≥ 75% | 4–8 | ≤ 2 gates (few access roads); most buildings post-2000 if `start_date` exists |
| 4 | house_district (L) | 1,000–4,000 | residential ≥ 80%, mostly house types | ≤ 3 | — |
| 5 | house_street (S) | 1,000–5,000 | house types ≥ 80% | ≤ 3 | 5–30 buildings |
| 6 | village_core (M) | 300–2,000 | residential ≥ 70% | ≤ 3 | outside the compact city (urban-cluster, not urban-centre, density) |
| 7 | business_park (L) | ≤ 1,000 | office ≥ 60% | ≥ 4 | high ENACT `day_ratio` (≥ 3) |
| 8 | industrial_zone (M) | ≤ 300 | industrial ≥ 60% | ≤ 3 | — |
| 9 | mixed_centre (M) | ≥ 8,000 | residential 40–80%, retail + office ≥ 20% | ≥ 4 | inside the urban centre |
| 10 | single_block (S) | — | 1–2 apartment buildings | ≥ 8 | ≥ 1 access street |
| 11 | road_grid (L) | — | 0 (buildings dropped when copied) | — | drivable road density ≥ 15 km/km², taken from a type-1-like square |
| 12 | park (M) | ≤ 100 | building footprint ≤ 5% of area | — | ≥ 70% `leisure=park` / green land use; roads only on edges |

## 9. Stations

### Fire (СДПБЗН, Sofia Municipality)

Source for addresses and phones: open-data set "Списък на СДПБЗН/РДПБЗН – телефони и адреси", data.egov.bg, 2021-08-03, https://data.egov.bg/data/resourceView/52d47d80-1e68-41de-ba6a-7d4f71573b4b. Served districts come from https://sofia-fire.bg (pages "Вашите пожарни служби"). Confidence: **high** (official, but dated 2021; the 2026 site still lists exactly 01–09).

| unit | address | served districts |
|---|---|---|
| СДПБЗН (HQ, operational centre) | ул. „Екзарх Йосиф“ 46, 1000 | — |
| 01 РСПБЗН | ул. „Екзарх Йосиф“ 46А, 1000 | Средец, Оборище |
| 02 РСПБЗН | ул. „Петър Панайотов“ 10, 1231 | Сердика, Надежда, Нови Искър |
| 03 РСПБЗН | ул. „Сирма войвода“ 7, 1330 | Възраждане, Илинден, Красна поляна |
| 04 РСПБЗН | ул. „Филип Кутев“ 7, 1407 | Триадица, Лозенец |
| 05 РСПБЗН | ул. „Александър Екзарх“ 44, 1517 | Слатина, Подуяне |
| 06 РСПБЗН | ул. „Сияйна“ 3, 1619 | Овча купел, Красно село, Витоша |
| 07 РСПБЗН | ул. „Айдемир“ 5, 1756 | Младост, Студентски, Панчарево, Изгрев |
| 08 РСПБЗН | ул. „Поручик Неделчо Бончев“ 2, 1528 | Искър, Кремиковци |
| 09 РСПБЗН | бул. „Петър Дертлиев“ 8, 1335 | Люлин, Връбница, Банкя |

Notes:
- РДПБЗН София (ул. „Гео Милев“ 71) serves Sofia *oblast*, not the municipality.
- **Crews:** СДПБЗН states that "every day 120–140 firefighters and rescuers and **60–70 specialised vehicles**" are on duty in the capital (sofia-fire.bg, "С какво работим", https://sofia-fire.bg/content.php?cat=2&subcat=3&id=56&m=0). Medium confidence; no date given.
- **Per-station crews are not public.** Estimate: 120–140 people at about 4–5 per engine ≈ 25–35 crews → **about 3 crews per station** as a default. Low confidence.
- Whether outlying sub-stations (участъци) exist in Нови Искър, Банкя or Бухово was not found.

### Ambulance (ЦСМП – София)

| site | address | status | source |
|---|---|---|---|
| ЦСМП София (main base, "Сточна гара") | бул. „Васил Левски“ 129, 1202 | active | csmp-sofia.bg; MH list 2018 |
| ФСМП Банкя | ул. „Майор Коста Паница“ 10 (2018 list: №8) | listed 2016, 2018; in the station list since 2026-12-13 | MH, "Приложение № 1.1 Списък с адреси на всички обекти от СМП", 2018, https://old.mh.government.bg/media/filer_public/2018/03/21/prilozhenie_5.pdf |
| ФСМП Нови Искър | ул. „Искърско дефиле“ 121 | listed 2018 | same |
| ФСМП кв. Ботунец | ул. „Иван Шонев“ 2, at ДКЦ XVI (2018 list: ул. „Васил Левски“ 2) | listed 2016, 2018; in the station list since 2026-12-13 | same |
| Outreach teams Люлин, Студентски град, Надежда (polyclinic rooms) | — | **closed 2024** (municipality took the rooms back) | Webcafe.bg, https://webcafe.bg/obshtestvo/na-kolko-minuti-ot-zhivota-ste-geografiya-na-speshnata-pomosht-v-balgariya.html; Fakti.bg, 2026-11-28, https://fakti.bg/bulgaria/1105485-samo-226-ot-sofia-e-v-osemminutnia-obhvat-na-lineika |

Status per Todorov (Nov 2026 reports): of 4 outreach teams opened in 2011–2012, one became a filial and still works; three were closed. Inside the city, the base is essentially the single centre at Сточна гара.

Crews:
- **100 ambulances**, but not enough staff (director, BTA, 10 Dec 2025; via search, the page blocks automated access).
- On shift: "on average 10–12 teams for the whole city", sometimes 6–8; the Ministry of Health estimates 14 on average (zdrave.net, 19 June 2025, https://www.zdrave.net/Новини/Доц.-Спасков--Трябва-да-се-започне-от-промени-в-механизма-на-заплащането-в-спешната-помощ-/n34378). **Low confidence.**
- **Per-site crews are not public**; neither is a current official filial list (the csmp-sofia.bg "Структура" page is empty).
- Ambulances are often dispatched while already on the road, not from base. This is out of scope for the model but limits a station-based comparison.

## 10. Official response-time figures (sanity check)

| figure | value | source | confidence |
|---|---|---|---|
| Ambulance target, phase 2 (team accepts call → arrives) | red A1 ≤ **8 min**, yellow B2 ≤ 20 min, green C3 ≤ 120 min ("recommended") | Наредба № 3 от 6.10.2017 (медицински стандарт „Спешна медицина“), т. 4.2.1.1.2, https://www.mh.government.bg/upload/346/naredba_3_ot_6102017_g_za_utvyrjdavane_na_medicinski_standart_spesna_medicina.pdf | high |
| Share of Sofia residents within 8 min of the ambulance base (travel time only, no traffic) | **22.6%**; restoring the 3 closed outreach sites → about 2.5× more | Assoc. Prof. L. Todorov (SU, "Атлас на спешната медицинска помощ"), Nov 2026, via Fakti.bg / Taralej.bg / Dnes.bg | medium (method not published in detail) |
| Bulgaria within 30 min (modelled) | 98.16% of population | Todorov, BTA, https://www.bta.bg/bg/news/bulgaria/1253554 (title only, page blocked) | low-medium |
| Fire arrival time, Sofia | **not found** | GДПБЗН/СДПБЗН publish no average arrival time; mvr.bg analyses blocked automated access | — |
| External fire benchmark | 8 min in 90% of cases (German urban fire planning) | [WOE] introduction | medium (not Bulgarian) |

Use: the model's ambulance coverage from the Сточна гара base at 8 min should be near 22.6% of residents if traffic is off. That is a good first sanity check.

---

## Open / not found

1. TomTom: no daily data for the Christmas period, so `winter_holidays` is an estimate. Reuse licence of the embedded `weekHour` table is not stated.
2. `road_weight` per road type: no Sofia data; estimates only.
3. Node delays for roundabout, crossing and intersection: no measured emergency-vehicle values. The signal delay is derived from one German study. The spec uses one node-delay set for both validation (normal car) and emergency mode (see §2).
4. OSM `maxspeed` coverage in Sofia: not measured (Overpass refused).
5. Weather: no direct ice or fog speed data for urban emergency driving. The Open-Meteo archive has no `visibility`. `snow_depth` is in metres, not cm.
6. `partial_works_factor`: no measured source.
7. `hour_curve`: no Bulgarian hourly time-use data retrieved.
8. Future-district criteria: all estimates.
9. Ambulance: no official current list of filials or per-site crews; the teams-on-shift figure is from the press. Fire: no per-station crew numbers; existence of sub-stations unknown.
10. Fire response times in Sofia: no public figure.
