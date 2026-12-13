# Research: what is known about Sofia's ambulances

Researched 2026-12-13 for a rethink of how ambulances are modelled (today: every crew waits at its station, always free). Confidence: **high**, **medium**, **low**. Nothing here is in a spec yet.

## Demand

| Fact | Value | Source | Confidence |
|---|---|---|---|
| Calls handled by ЦСМП София | 137,000 in 2024 (≈ 375 a day, ≈ 16 an hour on average) | Director G. Gelev to BTA, Dec 2025 [BTA90] | medium (an interview, not a report) |
| Same, older | 431 calls a day (2012) | Capital, 2012 [CAP12] | low (old) |
| Share of calls that are not real emergencies | "70 % of signals are false" (old article) | zdrave.net [ZD70] | low |
| Calls by hour of day | not published | — | — |

## Share taken to hospital

| Fact | Value | Source | Confidence |
|---|---|---|---|
| Bulgaria, people served by ЦСМП, share hospitalised | 32.3 % (2024), 31.9 % (2025), 31.5 % (2023), 25.5 % (2016) | NSI "Здравеопазване" yearbooks [NSI] | high (national) |
| Sofia, 2015 to 20 June | 71,000 calls, 18,170 taken to hospital ≈ 26 % | puls.bg [PULS15] | medium (old) |
| Sofia, 2018 first half | 18,909 taken to hospital | utroruse / puls [UR18] | medium |
| Sofia by region in NSI tables | the yearbooks have a table by region (Здравеопазване 2023, served by region); the Sofia row is in the PDF | [NSI] | to read |

Starting value: **30 %** of calls end at a hospital, about **70 %** leave the crew free at the patient's address.

## Supply

| Fact | Value | Source | Confidence |
|---|---|---|---|
| Ambulances owned | 100 | [BTA90] | medium |
| Crews on duty per shift | about 40 (recent); 15–19 per 12-hour shift in 2018 | [BTA90-press], [UR18] | low (two very different numbers) |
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

- No published list of which Sofia hospitals receive ambulances, nor how many each gets. Press: crews "usually go to the state hospitals" [CAP14]; Pirogov, St Anna, Lozenets, St Ekaterina, VMA, Alexandrovska, Tokuda named as emergency receivers in various reports.
- Pirogov children's emergency: 220–240 children a day, under 1 % by ambulance [PIR].
- Fallback: hospitals with an emergency department from OSM plus a hand-kept list, patient taken to the nearest one (or by a distance-decay share).

## Not available publicly, to ask by access-to-information request (ЗДОИ) to ЦСМП София

1. Calls by hour of day and weekday, with the share that ended in transport.
2. Crews on duty per shift and where each starts.
3. Times per call: dispatch, arrival, leaving scene, arrival at hospital, free again.
4. Transports per receiving hospital.

## Sources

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
