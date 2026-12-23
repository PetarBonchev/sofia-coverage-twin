"""What the worker keeps in memory per data version (core/stack rules 6, 7)."""
from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Callable

import psycopg

from sct.logic import graph as G
from sct.logic import snapping as sn


@dataclass
class State:
    data_version: str
    graph: G.Graph
    snapper: sn.Snapper
    stations: list[dict]          # base stations: id, service, lon, lat, crews_total
    presets: dict | None = None   # future-district presets, loaded when a scenario first needs them
    kpi: dict | None = None       # population points, buildings and districts for KPIs (sct.compute.kpi_base)

    district_cache: tuple | None = None
    grid_cache: tuple | None = None
    hospitals: list | None = None
    travel_cache: object = None
    runs: OrderedDict = field(default_factory=OrderedDict)     # the last scenarios calculated (sct.compute.run)
    kpis: OrderedDict = field(default_factory=OrderedDict)     # and their KPIs, unrounded

    def district(self, conn, additions, params):
        from sct.logic.additions import apply
        key = (json.dumps(additions, sort_keys=True), params["gate_radius"])
        if self.district_cache is None or self.district_cache[0] != key:
            self.district_cache = key, apply(self.graph, additions, self.presets_of(conn), params)
        return self.district_cache[1]

    def presets_of(self, conn: psycopg.Connection) -> dict:
        if self.presets is None:
            from sct.data import presets
            self.presets = presets.of_version(conn, self.data_version)
        return self.presets


def load_state(conn: psycopg.Connection, data_version: str) -> State:
    g = G.load(conn, data_version)
    rows = conn.execute(
        "SELECT id, service, ST_X(geom), ST_Y(geom), crews_total FROM data.station WHERE data_version = %s ORDER BY id",
        (data_version,)).fetchall()
    stations = [{"id": r[0], "service": r[1], "lon": r[2], "lat": r[3], "crews_total": r[4]} for r in rows]
    from sct.data.hospitals import sites
    return State(data_version, g, sn.Snapper(g), stations, hospitals=sites(conn, data_version))


class StateCache:
    """Rule 6: the road graph of the current data version stays in memory and
    is reloaded only when the data version changes."""

    def __init__(self, loader: Callable[[psycopg.Connection, str], State] = load_state):
        self._loader = loader
        self._state: State | None = None
        self._lock = threading.Lock()
        self.loads = 0

    def get(self, conn: psycopg.Connection, data_version: str) -> State:
        with self._lock:
            if self._state is None or self._state.data_version != data_version:
                self._state = self._loader(conn, data_version)
                self.loads += 1
            return self._state


def cache_key(process: str, scenario_key: str) -> str:
    return hashlib.sha256(f"{process}:{scenario_key}".encode()).hexdigest()


def cached(conn: psycopg.Connection, process: str, scenario_key: str, data_version: str,
           compute: Callable[[], dict]) -> tuple[dict, bool]:
    """Rule 7: the same scenario on the same data returns the stored result.
    Returns (result, hit)."""
    key = cache_key(process, data_version + ":" + scenario_key)
    row = conn.execute("SELECT result FROM result_cache WHERE key = %s", (key,)).fetchone()
    if row is not None:
        return row[0], True
    result = compute()
    conn.execute("INSERT INTO result_cache (key, process, data_version, result) VALUES (%s, %s, %s, %s) "
                 "ON CONFLICT (key) DO NOTHING", (key, process, data_version, json.dumps(result)))
    conn.commit()
    return result, False
