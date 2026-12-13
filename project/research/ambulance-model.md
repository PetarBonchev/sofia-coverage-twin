# Research: what is known about Sofia's ambulances

The earlier model assumed every crew was free and waiting at its station. The research below informed the new simulation. The [implementation and independent checks](#implementation-and-independent-checks-13-december-2026) describe the assumptions in use. Evidence is rated **high**, **medium** or **low** confidence.

## Demand

| Fact | Value | Source | Confidence |
|---|---|---|---|
| Calls handled by ЦСМП София | 137,000 in 2024 (≈ 375 a day, ≈ 16 an hour on average) | Director G. Gelev to BTA, Dec 2025 [BTA90] | medium (an interview, not a report) |
| Same, 2023 | 134,337 calls to addresses | skener.news, 2024 [SK23] | medium (secondary report of ЦСМП figures) |
| Same, 2018 | 71,492 in the first half (≈ 143,000 a year) | zdrave.net snippet [ZD70] | low |
| Same, older | 431 calls a day (2012) | Capital, 2012 [CAP12] | low (old) |
| Share of calls that are not real emergencies | "70 % of signals are false" (old article) | zdrave.net [ZD70] | low |
| Calls by hour of day | not published | — | — |

## Share taken to hospital

| Fact | Value | Source | Confidence |
|---|---|---|---|
| Bulgaria, people served by ЦСМП, share hospitalised | 32.3 % (2024), 31.9 % (2025), 31.5 % (2023), 25.5 % (2016) | NSI "Здравеопазване" yearbooks [NSI] | high (national) |
| Sofia, 2015 to 20 June | 71,000 calls, 18,170 taken to hospital ≈ 26 % | puls.bg [PULS15] | medium (old) |
| Sofia, 2018 first half | 18,909 taken to hospital | utroruse / puls [UR18] | medium |
| Sofia, 2023 | 37,178 transported of 134,337 calls ≈ **27.7 %** | [SK23] | medium |
| Sofia, 2018 | 34,418 transported (to 49 hospitals) of ≈ 143,000 calls ≈ 24 % | [SK18] | medium |
| Sofia by region in NSI tables | the yearbooks have a table by region (Здравеопазване 2023, served by region); the Sofia row is in the PDF | [NSI] | to read |

Starting values: **136,000 calls a year** (mean of 2023 and 2024, spread equally over the hours: no hourly data), **28 %** end at a hospital (Sofia 2023), about **72 %** leave the crew free at the patient's address.

## Supply

| Fact | Value | Source | Confidence |
|---|---|---|---|
| Ambulances owned | 100 | [BTA90] | medium |
| Crews on duty per shift | about 40 (recent); 15–19 per 12-hour shift in 2018; 19 duty teams in 2012. Owner's estimate: **30 or fewer available in a given hour** (rest, breaks): starting value 30 | [BTA90-press], [UR18] | low (two very different numbers) |
| Staffing | over 200 of 900 posts empty; seeking 140 medics and 70 nurses | [BTA90], press | medium |
| Shifts | 12-hour duties | ЦСМП rules [PRAV] | high |
| Where crews start | mostly the central base near the Central Railway Station; three outposted teams were closed (Todorov) | [TOD] | medium — **check against our station list** |

## Times

| Fact | Value | Source | Confidence |
|---|---|---|---|
| Legal targets | 8 min critical, 20 min urgent, 120 min stable | Наредба 12 / medical standard [STD] | high |
| Sofia population within 8 min of travel | 22.6 % (optimistic, travel only), Bulgaria 52.6 % | Todorov, Sofia University, 2025–26 [TOD] | medium (method not published) |
| Time on scene | about 20–23 min | French EMS study [SCENE] | medium (abroad) |
| Hospital handover | no Sofia figure; NHS counts from wheels stop, flags 30 and 60 min | [NHS] | low for Sofia |
| Busy share of crews (utilisation) | not published | — | — |

Estimate: average time a crew is tied to one call ≈ 60 min (≈ 12 min to get there, 22 on scene, and for the 30 % taken to hospital about 15 driving and 20–30 handing over). With 16 calls an hour that is ≈ 16 crew-hours of work each hour: about **40 % busy with 40 crews**, close to **100 % with 16–19**. Which crew count is true decides the whole model.

## Hospitals

- Transports by ЦСМП София per hospital, 2023 [SK23] (share of 37,178): St Anna 7,943 (21.4 %), Pirogov 6,316 (17.0 %), Tsaritsa Yoanna – ISUL 2,882 (7.8 %), VMA 2,713 (7.3 %), Alexandrovska 2,455 (6.6 %), Sofiamed 824 (2.2 %), Tokuda 768 (2.1 %), Government hospital 187, St Sofia 14. The rest (≈ 35 %) went to hospitals named without counts: National Cardiology Hospital (2,821 in 2018), First City Hospital, MVR hospital, Infectious diseases hospital, City Clinic, Serdika, Second City Hospital, Shipkovenski. 40 of 82 Sofia hospitals took no ambulance patients in 2023; St Ivan Rilski took none in 2018 or 2023; Vita, Nadezhda, Doverie, Evropa handle no emergencies.
- 2018 [SK18]: St Anna 8,504 and Pirogov ≈ 8,100 at the top, then National Cardiology Hospital 2,821, ISUL 3,266, VMA 1,790.
- Older notes: Press: crews "usually go to the state hospitals" [CAP14]; Pirogov, St Anna, Lozenets, St Ekaterina, VMA, Alexandrovska, Tokuda named as emergency receivers in various reports.
- Pirogov children's emergency: 220–240 children a day, under 1 % by ambulance [PIR].
- Fallback: hospitals with an emergency department from OSM plus a hand-kept list, patient taken to the nearest one (or by a distance-decay share).

## Not available publicly, to ask by access-to-information request (ЗДОИ) to ЦСМП София

1. Calls by hour of day and weekday, with the share that ended in transport.
2. Crews on duty per shift and where each starts.
3. Times per call: dispatch, arrival, leaving scene, arrival at hospital, free again.
4. Transports per receiving hospital.

## Sources

- [SK23] http://skener.news/2024/05/08/най-много-линейки-в-софия-хвърчат-към/ (2023 figures)
- [SK18] https://skener.news/2019/01/29/линейките-в-софия-карат-най-много-болн/ (2018 figures)
- [BTA90] https://www.bta.bg/bg/news/bulgaria/1025332-v-tsentara-za-speshna-meditsinska-pomosht-v-sofiya-otbelyazvat-90-godini-ot-sazd ; https://www.bta.bg/en/news/1024927-sofia-emergency-medical-centre-marks-90th-anniversary
- [BTA90-press] https://pirinsko.com/speshnata-pomosht-se-e-otzovala-na-137-hilqdi-povikvaniq-za-godina-171616/
- [NSI] https://www.nsi.bg/file/33011/Zdraveopazvane_2025.pdf ; https://www.nsi.bg/sites/default/files/files/publications/Zdraveopazvane_2024.pdf ; https://www.nsi.bg/sites/default/files/files/publications/Zdraveopazvane_2023.pdf
- [PULS15] https://www.puls.bg/novini-i-sbitiia-c-2/14-nakazani-sluzhiteli-na-speshna-pomoshch-za-2015-g-n-23952
- [UR18] https://utroruse.com/article/716498/
- [ZD70] https://www.zdrave.net/Новини/70--от-сигналите-до-ЦСМП-София-са-фалшиви/n6948
- [CAP12] https://www.capital.bg/politika_i_ikonomika/bulgaria/2012/03/02/1779337_speshna_pomosht_za_speshnata_pomosht/
- [CAP14] https://www.capital.bg/politika_i_ikonomika/bulgaria/2014/06/07/2316904_kude_mi_e_lineikata/
- [TOD] https://btvnovinite.bg/predavania/lice-v-lice/doc-leonid-todorov-samo-22-6-ot-sofijanci-mogat-da-badat-dostignati-ot-linejka-v-ramkite-na-8-minuti.html ; https://fakti.bg/bulgaria/1105485-samo-226-ot-sofia-e-v-osemminutnia-obhvat-na-lineika
- [STD] https://www.mh.government.bg/upload/4278/naredba-12ot30dekemvri-za-medicinski-standart-speshna-medecina.pdf
- [PRAV] https://www.csmp-sofia.bg/wp-content/uploads/documents/pravilnik-csmp.pdf
- [PIR] https://bntnews.bg/news/bez-narusheniya-v-pirogov-no-s-propuski-v-deistviyata-na-speshnata-pomosht-po-sluchaya-s-rosen-1425691news.html
- [SCENE] https://pmc.ncbi.nlm.nih.gov/articles/PMC4169798/table/Tab3
- [NHS] https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2025/08/Ambulance-Collection-Electronic-Submissions-NHSE-v1.9.pdf

## Implementation and independent checks, 13 December 2026

The [Ministry contract directory, p. 83, entries 87–90](https://www.is-bg.net/upload/3554/Договор%20СИ%20МЗ.pdf#page=83) supports the four homes in the [station list](../server/data/stations.json). We allocate 30 crews in proportion to listed staffing weights, breaking ties by ID. With equal weights this is 8, 8, 7 and 7. These are assumptions about staffing. A per-station edit replaces its allocation. A scenario can then set a different count or mark particular crews busy.

The [receiver list](../server/data/hospitals.json) records 17 sites, using the [2023 transport counts](https://skener.news/2024/05/08/най-много-линейки-в-софия-хвърчат-към/) and centroids from the Sofia OSM extract. City Clinic is assigned to the Vitosha campus. A positive emergency flag requires an explicit OSM tag or department documentation, including [Lozenets](https://new.lozenetz-hospital.bg/bg/departments/18) and the [Interior Ministry hospital](https://www.mvr.bg/upload/17439/osm.pdf#page=1). A negative flag includes unconfirmed departments. This list is for simulation and cannot tell patients which facility can receive them now.

For each of 200 stratified population draws, the nine published shares are weighted by inverse travel seconds with a two-minute offset, preserving their combined mass. The nearest unreported receiver gets the remainder. The simulation treats the trip back to base as completed if no call arrives before the return time. A fixed per-home seed keeps crew draws paired between edits. Incident medians condition on a first or full arrival respectively. Shortage probability counts every snapshot. The dashed perimeter approximates directed reach by the edges of occupied 100 m road-node cells. The probabilities use network times directly.

### Aggregate checks

[Initial report](ambulance-report.json) and [calibration trial](ambulance-calibration.json) include every hospital, parameters, references and signed gaps. Unreported counts have null references and gaps. The [annual distance reference](https://www.bta.bg/bg/news/bulgaria/regional-news/sofia-grad/1025332-v-tsentara-za-speshna-meditsinska-pomosht-v-sofiya-otbelyazvat-90-godini-ot-sazd) is approximate.

| Measure | Reference | Initial | Trial |
| --- | ---: | ---: | ---: |
| Residents within 8 minutes of driving | 22.6% | 21.848% | 21.848% |
| Annual kilometres | 2,500,000 | 2,771,023 | 2,468,626 |
| Combined error | 0 | 0.06887 | 0.03307 |

The residents check uses drive time alone from all homes. It excludes turnout, walking and availability, so changing the shift cannot improve it. Coverage on the map includes all three. Annual distance uses the fastest outbound, transfer and completed return legs on the clear Monday 08:00 network of 14 December, weighted by hourly demand and the probability of completing a return. Partial returns, dispatch from the field, seasonality and daily variation in traffic are sources of uncertainty.

The score averages relative error in resident reach, total absolute transport error divided by reported transports, and relative distance error. The search tries 32 seeded joint proposals. A lower total can hide a worse individual hospital fit. The same aggregates guide and score the trial, so it provides no independent test of predictive accuracy. No trial parameters have been applied to shared Settings.
