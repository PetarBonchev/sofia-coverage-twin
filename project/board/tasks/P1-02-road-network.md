---
id: P1-02
title: Road network: segments, nodes, node types, contraflow
specs: core/data/road-network
needs: P1-01, P0-06
status: done
owner: claude
updated: 2026-12-11
---
Built: `sct.data.road_network` splits drivable OSM ways at intersections, delay nodes and property changes into directed segments with contraflow, node types and BG maxspeed parsing; stored per data version after each OSM sync (Sofia: 70k nodes, 169k segments, 17 s). Drivable set in Q2.
