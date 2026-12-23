---
id: Q1
status: answered
blocks: 
asked: 2026-12-11
answer: Not needed any more (2026-12-23). Google's terms forbid keeping Routes API times and building on them; validation uses bus positions and recorded car drives instead.
---
quality/fixtures rule 4 asks for recorded Routes API answers. No Routes API key was available, so `server/tests/fixtures/recorded/routes_api_compute_routes.json` is a stand-in in the documented response shape, marked `"recorded": false`. Nothing is blocked yet; validation (P7-02) will need real answers.

Options:
1. Put a key in `.env` as `GOOGLE_ROUTES_API_KEY`; the next agent records 3 real answers and replaces the stand-in.
2. Keep the stand-in until P7-02 and record then.

Recommendation: 1, so validation tests are written against real answers from the start.
