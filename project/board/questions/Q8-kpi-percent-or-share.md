---
id: Q8
status: answered
blocks: 
asked: 2026-12-12
answer: go with recommended
---
Conventions rule 3 says shares go out as 0–1 in fields named `..._share`, but kpis/logic defines the KPIs as percentages with ids such as `reached_8`. The export CSV columns use those ids too (`reached_8_A`). The `kpis`, `compare` and `recommend` jobs now send the KPI ids with percentages (`reached_8: 62.5`). Nothing is blocked.

Options:
1. Keep the KPI ids with percentages in the API, and treat rule 3 as applying only to fields named `_share`.
2. Send shares 0–1 under new names (`reached_8_share: 0.625`) in the API, and keep percentages only for display and exports.

Recommendation: 1. The KPI ids then mean the same thing in the API, the exports and the UI, and the client needs no conversion.
