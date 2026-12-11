# core/data/districts — Districts of Sofia

## Dependencies
- core/data/sources

## Input
- District borders from Sofiaplan (urbandata.sofia.bg).
- Residents per district from the NSI census 2021.

## Output
- One record per district: `id`, `name_bg`, `name_en`, `geometry` (EPSG:4326), `residents_2021`.

## Rules
1. There are 24 districts, together covering Sofia Municipality.
2. Borders and census counts are joined by district name; every district must get exactly one count. If a name does not match, loading stops and reports it.
3. `name_en` is the official Bulgarian transliteration of `name_bg`.
4. A point belongs to the district its location falls in. A point on a border belongs to the district with the smaller `id`.
5. A point outside all districts is outside Sofia Municipality and is not used.

## Examples
- `{name_bg: "Люлин", name_en: "Lyulin", residents_2021: ...}`.
- A population point centre inside Mladost → district Mladost; it is scaled with Mladost's census total (core/data/population).

## Out of scope
- Smaller units (neighbourhoods, statistical areas).

## Open questions
- 
