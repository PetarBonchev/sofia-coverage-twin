---
id: P7-06
title: Live twin: hourly runs for now and the next 24 hours, history, alerts
specs: live/logic (rules 1–4)
needs: P2-07, P3-01, P1-08
status: done
owner: claude
updated: 2026-12-12
---
Built: hourly `live` job (sync submits at minute 0, worker runs now + 24 forecast hours), live_kpi history pruned after live_history_days, alerts vs the same hour a week earlier with causes and a recommend (move) offer, GET /api/v1/live for the app; tests for rules 1-4 and the example (real Sofia run: 42 s).
