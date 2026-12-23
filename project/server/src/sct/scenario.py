"""The scenario: the full set of inputs for one calculation (scenarios/data).

`parse` turns API JSON into a Scenario (every field has a default, so `{}`
is valid); `apply_stations` and `conditions` turn it into what routing needs.
"""
from __future__ import annotations

import hashlib
import math
import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sct.logic import travel_time as tt
from sct.parameters import PARAMETERS, ROAD_TYPES, resolve

SOFIA = ZoneInfo("Europe/Sofia")
SERVICES = ("ambulance", "fire")
WEATHER = ("live", "clear", "rain", "heavy_rain", "snow", "ice", "fog")


class ScenarioError(Exception):
    """Invalid scenario input; `code` and `params` follow the API error format."""

    def __init__(self, code: str, params: dict | None = None):
        super().__init__(code)
        self.code, self.params = code, params or {}


@dataclass
class Works:
    segment: int                 # segment id
    state: str                   # partial | full
    direction: str = "both"      # both | one (the segment's own direction)


@dataclass
class StationChange:
    action: str                  # add | move | remove | set_crews
    id: str | None = None
    service: str | None = None
    location: tuple[float, float] | None = None
    crews: int | None = None
    busy: int = 0


@dataclass
class Incident:
    location: tuple[float, float]
    ambulance: int = 0
    fire: int = 0


@dataclass
class Scenario:
    time: datetime
    holiday: bool = False
    weather: str = "live"
    works: list[Works] = field(default_factory=list)
    stations: list[StationChange] = field(default_factory=list)
    additions: list[dict] = field(default_factory=list)
    incidents: list[Incident] = field(default_factory=list)
    parameters: dict = field(default_factory=dict)

    # rules 1-3
    @property
    def day_type(self) -> str:
        return tt.day_type(self.local_time.date(), self.holiday)

    @property
    def month(self) -> int:
        return self.local_time.month

    @property
    def hour(self) -> int:
        return self.local_time.hour

    @property
    def local_time(self) -> datetime:
        return self.time.astimezone(SOFIA)

    def season(self, p: dict) -> str:
        return tt.season_of(self.local_time.date(), p)

    def params(self) -> dict:
        return resolve(self.parameters)

    def to_json(self) -> dict:
        d = asdict(self)
        d["time"] = self.local_time.isoformat()
        return d

    def key(self, data_version: str) -> str:
        """Hash of the scenario and the data version (core/stack rule 7)."""
        from sct.parameters import BASE
        body = json.dumps({"base": BASE.get(), "model":9, "scenario": self.to_json(), "data_version": data_version}, sort_keys=True,
                          separators=(",", ":"))
        return hashlib.sha256(body.encode()).hexdigest()

    def has_changes(self) -> bool:
        """compare/logic rule 4: anything besides time and weather."""
        return bool(self.works or self.stations or self.additions or self.incidents or self.parameters)


# ---------------------------------------------------------------- parsing
def _loc(v, where: str) -> tuple[float, float]:
    if (not isinstance(v, (list, tuple)) or len(v) != 2
            or not all(isinstance(x, (int, float)) for x in v)
            or not (-180 <= v[0] <= 180 and -90 <= v[1] <= 90)):
        raise ScenarioError("invalid_location", {"field": where})
    return float(v[0]), float(v[1])


def _items(body: dict, field: str, code: str) -> list[dict]:
    """A list of objects; null counts as empty."""
    v = body.get(field) or []
    if not isinstance(v, list) or not all(isinstance(x, dict) for x in v):
        raise ScenarioError(code, {"field": field})
    return v


def _int(v, where: str, low: int = 0) -> int:
    if not isinstance(v, int) or isinstance(v, bool) or v < low:
        raise ScenarioError("invalid_number", {"field": where})
    return v


def parse(body: dict | None, now: datetime | None = None) -> Scenario:
    body = body or {}
    if not isinstance(body, dict):
        raise ScenarioError("invalid_scenario")
    unknown = set(body) - {"time", "holiday", "weather", "works", "stations", "additions", "incidents",
                           "parameters", "name"}
    if unknown:
        raise ScenarioError("unknown_field", {"field": sorted(unknown)[0]})

    if "time" in body and body["time"] is not None:
        try:
            t = datetime.fromisoformat(body["time"])
        except (TypeError, ValueError):
            raise ScenarioError("invalid_time", {"field": "time"})
        if t.tzinfo is None:
            t = t.replace(tzinfo=SOFIA)
    else:
        t = (now or datetime.now(SOFIA))
    t = t.astimezone(SOFIA).replace(minute=0, second=0, microsecond=0)   # one hour (time-of-day)

    weather = body.get("weather", "live")
    if weather not in WEATHER:
        raise ScenarioError("invalid_weather", {"field": "weather", "value": str(weather)})

    works = []
    for i, w in enumerate(_items(body, "works", "invalid_works")):
        where = f"works[{i}]"
        if w.get("state") not in ("partial", "full") or w.get("direction", "both") not in ("both", "one"):
            raise ScenarioError("invalid_works", {"field": where})
        works.append(Works(_int(w.get("segment"), where), w["state"], w.get("direction", "both")))

    changes = []
    for i, c in enumerate(_items(body, "stations", "invalid_station_change")):
        where = f"stations[{i}]"
        a = c.get("action")
        if a == "add":
            if c.get("service") not in SERVICES:
                raise ScenarioError("invalid_service", {"field": where})
            changes.append(StationChange("add", service=c["service"], location=_loc(c.get("location"), where),
                                         crews=_int(c.get("crews", 1), where, 1)))
        elif a == "move":
            changes.append(StationChange("move", id=str(c.get("id")), location=_loc(c.get("location"), where)))
        elif a == "remove":
            changes.append(StationChange("remove", id=str(c.get("id"))))
        elif a == "set_crews":
            crews, busy = _int(c.get("crews"), where), _int(c.get("busy", 0), where)
            if busy > crews:
                raise ScenarioError("busy_over_crews", {"field": where})
            changes.append(StationChange("set_crews", id=str(c.get("id")), crews=crews, busy=busy))
        else:
            raise ScenarioError("invalid_station_change", {"field": where})

    incidents = []
    for i, x in enumerate(_items(body, "incidents", "invalid_incident")):
        where = f"incidents[{i}]"
        inc = Incident(_loc(x.get("location"), where), _int(x.get("ambulance", 0), where), _int(x.get("fire", 0), where))
        if inc.ambulance + inc.fire == 0:
            raise ScenarioError("incident_needs_crews", {"field": where})
        incidents.append(inc)

    params = body.get("parameters", {}) or {}
    if not isinstance(params, dict):
        raise ScenarioError("invalid_number", {"field": "parameters"})
    for name in params:
        if name not in PARAMETERS:
            raise ScenarioError("unknown_parameter", {"name": name})

    # Fleet dimensions and probabilities must also be safe when supplied by a saved scenario.
    from sct.model_settings import valid
    for name in params.keys() & {"ambulance_calls_per_year", "ambulance_snapshots", "ambulance_crews_on_duty",
                                "ambulance_call_hour_curve", "scene_time_s", "handover_s", "hospital_share",
                                "max_walk", "walk_speed", "cutoff", "gate_radius", "area_cell_m",
                                "population_smooth_cells"}:
        if not valid(name, params[name], PARAMETERS[name].default):
            raise ScenarioError("invalid_number", {"field": name})
    if "ambulance_call_hour_curve" in params:
        total = sum(params["ambulance_call_hour_curve"])
        if not total:
            raise ScenarioError("invalid_number", {"field": "ambulance_call_hour_curve"})
        params = {**params, "ambulance_call_hour_curve": [x / total for x in params["ambulance_call_hour_curve"]]}
    additions = body.get("additions", []) or []
    if not isinstance(additions, list):
        raise ScenarioError("invalid_additions", {"field": "additions"})
    additions = [_addition(a, f"additions[{i}]") for i, a in enumerate(additions)]

    return Scenario(t, bool(body.get("holiday", False)), weather, works, changes, additions, incidents, params)


PRESET_TYPES = tuple(PARAMETERS["preset_criteria"].default)
DRAWN_ROAD_TYPES = tuple(t for t in ROAD_TYPES if t != "other")


def _addition(a, where: str) -> dict:
    """future-district/data: a placed preset, a single building or a drawn road."""
    if not isinstance(a, dict):
        raise ScenarioError("invalid_addition", {"field": where})
    kind = a.get("kind")
    if kind == "preset":
        if a.get("type") not in PRESET_TYPES:
            raise ScenarioError("invalid_preset_type", {"field": where})
        rot = a.get("rotation", 0)
        if not isinstance(rot, (int, float)) or isinstance(rot, bool) or not math.isfinite(rot):
            raise ScenarioError("invalid_number", {"field": where})
        return {"kind": "preset", "type": a["type"], "location": list(_loc(a.get("location"), where)),
                "rotation": float(rot) % 360}
    if kind == "building":
        if not isinstance(a.get("building_type"), str) or not a["building_type"]:
            raise ScenarioError("invalid_addition", {"field": where})
        return {"kind": "building", "location": list(_loc(a.get("location"), where)),
                "building_type": a["building_type"], "residents": _int(a.get("residents", 0), where)}
    if kind == "road":
        line = a.get("line")
        if a.get("road_type") not in DRAWN_ROAD_TYPES or not isinstance(line, list) or len(line) < 2:
            raise ScenarioError("invalid_addition", {"field": where})
        return {"kind": "road", "road_type": a["road_type"], "line": [list(_loc(q, where)) for q in line]}
    raise ScenarioError("invalid_addition", {"field": where})


# ---------------------------------------------------------------- applying
@dataclass
class EffectiveStation:
    id: str
    service: str
    lon: float
    lat: float
    crews_total: int
    crews_free: int


def apply_stations(base: list[dict], changes: list[StationChange]) -> list[EffectiveStation]:
    """Station changes in list order. `base`: rows with id, service, lon, lat,
    crews_total. With no changes every crew is free (core/data/stations rule 5).
    Added stations get ids `new1`, `new2`, … in order."""
    out = {b["id"]: EffectiveStation(b["id"], b["service"], b["lon"], b["lat"], b["crews_total"], b["crews_total"])
           for b in base}
    added = 0
    for c in changes:
        if c.action == "add":
            added += 1
            sid = f"new{added}"
            out[sid] = EffectiveStation(sid, c.service, c.location[0], c.location[1], c.crews, c.crews)
            continue
        if c.id not in out:
            raise ScenarioError("station_not_found", {"id": c.id})
        s = out[c.id]
        if c.action == "move":
            s.lon, s.lat = c.location
        elif c.action == "remove":
            del out[c.id]
        elif c.action == "set_crews":
            s.crews_total, s.crews_free = c.crews, c.crews - c.busy
    return list(out.values())


def conditions(s: Scenario, weather: str, g, p: dict, mode: str = "emergency",
               parts: dict[int, list[int]] | None = None) -> tt.Conditions:
    """Scenario → travel-time conditions on graph `g`. `weather` is the
    resolved condition (live weather already looked up). `parts`: segments
    split by additions → all their pieces, which share the works."""
    works = []
    idx = g.seg_index() if s.works else {}
    for w in s.works:
        if w.segment not in idx:
            raise ScenarioError("segment_not_found", {"id": w.segment})
        for piece in (parts or {}).get(w.segment, [w.segment]):
            works.append((idx[piece], w.state, w.direction))
    return tt.Conditions(s.day_type, s.hour, s.season(p), weather, tt.expand_works(g, works), mode)
