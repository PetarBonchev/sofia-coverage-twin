---
id: P2-01
title: Segment travel time with all factors, and car mode
specs: core/logic/travel-time/segment-time, core/logic/travel-time/base-speed, core/logic/travel-time/intersections, core/logic/travel-time/time-of-day, core/logic/travel-time/weather, core/logic/travel-time/works
needs: P1-02, P0-02, P0-06
status: done
owner: claude
updated: 2026-12-11
---
Built: `sct.logic.travel_time` (base speed, node delay, time of day with season/holiday, weather, works incl. direction, segment time in emergency and car mode) as scalar rules and a vectorised `segment_times` over `sct.logic.graph.Graph`; matches the test city answers; Sofia in 0.08 s.
