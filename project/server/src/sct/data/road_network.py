"""Road network from OSM: segments and nodes (core/data/road-network)."""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import osmium
import psycopg
from pyproj import Geod

GEOD = Geod(ellps="WGS84")

# Drivable roads. The spec does not list them; this is the usual car-road set
# (see board question Q2). Ways with access=no/private are dropped.
DRIVABLE = {
    "motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link",
    "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
    "residential", "living_street", "service", "road",
}
NO_ACCESS = {"no", "private"}
IMPLIED_ONEWAY = {"motorway"}           # OSM convention
NODE_TYPES = ("traffic_signals", "roundabout", "signal_crossing", "crossing", "intersection", "none")

# Bulgarian zone limits (OSM maxspeed=BG:*)
ZONE_KMH = {"BG:urban": 50, "BG:rural": 90, "BG:trunk": 120, "BG:motorway": 140, "BG:living_street": 20}


@dataclass
class Segment:
    id: int
    from_node: int
    to_node: int
    length_m: float
    road_type: str
    speed_limit_kmh: float | None
    contraflow: bool
    coords: list[tuple[float, float]]   # lon, lat
    osm_way: int


@dataclass
class Node:
    id: int
    node_type: str
    lon: float
    lat: float


@dataclass
class Network:
    nodes: dict[int, Node] = field(default_factory=dict)
    segments: list[Segment] = field(default_factory=list)


def parse_maxspeed(value: str | None) -> float | None:
    if not value:
        return None
    v = value.strip()
    if v in ZONE_KMH:
        return float(ZONE_KMH[v])
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(mph)?", v)
    if not m:
        return None
    kmh = float(m.group(1))
    return round(kmh * 1.609344, 1) if m.group(2) else kmh


def oneway_direction(tags: dict) -> int:
    """1 = one-way along the way, -1 = against it, 0 = two-way."""
    v = tags.get("oneway")
    if v in ("yes", "true", "1"):
        return 1
    if v in ("-1", "reverse"):
        return -1
    if v in ("no", "false", "0"):
        return 0
    if tags.get("junction") in ("roundabout", "circular") or tags.get("highway") in IMPLIED_ONEWAY:
        return 1
    return 0


@dataclass
class _Way:
    id: int
    nodes: list[int]
    coords: list[tuple[float, float]]
    tags: dict


def read_osm(path: Path) -> tuple[list[_Way], dict[int, dict]]:
    ways: list[_Way] = []
    node_tags: dict[int, dict] = {}
    for obj in osmium.FileProcessor(str(path)).with_locations():
        if obj.is_node():
            hw = obj.tags.get("highway")
            if hw in ("traffic_signals", "crossing"):
                node_tags[obj.id] = {k: v for k, v in obj.tags}
        elif obj.is_way():
            tags = {k: v for k, v in obj.tags}
            if tags.get("highway") not in DRIVABLE or tags.get("area") == "yes":
                continue
            if tags.get("access") in NO_ACCESS and tags.get("emergency") not in ("yes", "designated"):
                continue
            ids, coords = [], []
            for n in obj.nodes:
                if not n.location.valid():
                    continue
                if ids and ids[-1] == n.ref:
                    continue
                ids.append(n.ref)
                coords.append((n.location.lon, n.location.lat))
            if len(ids) >= 2:
                ways.append(_Way(obj.id, ids, coords, tags))
    return ways, node_tags


def build(path: Path) -> Network:
    ways, node_tags = read_osm(path)
    return build_from(ways, node_tags)


def build_from(ways: list[_Way], node_tags: dict[int, dict]) -> Network:
    # neighbours of every node over all drivable ways (undirected) → arms
    arms: dict[int, set[int]] = defaultdict(set)
    uses: dict[int, int] = defaultdict(int)        # how many way positions touch the node
    on_roundabout: set[int] = set()
    joins_roundabout: set[int] = set()
    for w in ways:
        rb = w.tags.get("junction") in ("roundabout", "circular")
        for i, n in enumerate(w.nodes):
            uses[n] += 1
            if i > 0:
                arms[n].add(w.nodes[i - 1])
            if i < len(w.nodes) - 1:
                arms[n].add(w.nodes[i + 1])
            (on_roundabout if rb else joins_roundabout).add(n)

    def node_type(n: int) -> str:
        t = node_tags.get(n, {})
        if t.get("highway") == "traffic_signals":
            return "traffic_signals"
        if n in on_roundabout and (n in joins_roundabout or len(arms[n]) >= 3):
            return "roundabout"
        if t.get("highway") == "crossing":
            signalled = t.get("crossing") == "traffic_signals" or t.get("crossing:signals") == "yes"
            return "signal_crossing" if signalled else "crossing"
        if len(arms[n]) >= 3:
            return "intersection"
        return "none"

    # Split points (rules 1, 2): way ends, nodes shared by ways or met twice,
    # and nodes that carry a delay.
    def is_split(n: int) -> bool:
        return uses[n] > 1 or node_type(n) != "none"

    net = Network()
    next_id = 1
    for w in ways:
        cuts = [0] + [i for i in range(1, len(w.nodes) - 1) if is_split(w.nodes[i])] + [len(w.nodes) - 1]
        direction = oneway_direction(w.tags)
        road_type = w.tags["highway"]
        limit = parse_maxspeed(w.tags.get("maxspeed"))
        for a, b in zip(cuts, cuts[1:]):
            ids, coords = w.nodes[a:b + 1], w.coords[a:b + 1]
            lons, lats = zip(*coords)
            length = GEOD.line_length(lons, lats)
            for n, c in ((ids[0], coords[0]), (ids[-1], coords[-1])):
                if n not in net.nodes:
                    net.nodes[n] = Node(n, node_type(n), c[0], c[1])
            # rule 3 / 4: one segment per direction; the wrong way is contraflow
            fwd_contra = direction == -1
            back_contra = direction == 1
            net.segments.append(Segment(next_id, ids[0], ids[-1], length, road_type, limit, fwd_contra, coords, w.id))
            net.segments.append(Segment(next_id + 1, ids[-1], ids[0], length, road_type, limit, back_contra, coords[::-1], w.id))
            next_id += 2
    return net


def store(conn: psycopg.Connection, data_version: str, fetch_id: int, net: Network) -> None:
    conn.execute("DELETE FROM data.road_segment WHERE data_version = %s", (data_version,))
    conn.execute("DELETE FROM data.road_node WHERE data_version = %s", (data_version,))
    with conn.cursor() as cur:
        with cur.copy("COPY data.road_node (data_version, id, node_type, geom, fetch_id) FROM STDIN") as cp:
            for n in net.nodes.values():
                cp.write_row((data_version, n.id, n.node_type, f"SRID=4326;POINT({n.lon} {n.lat})", fetch_id))
        with cur.copy("COPY data.road_segment (data_version, id, from_node, to_node, length_m, road_type, "
                      "speed_limit_kmh, contraflow, osm_way, geom, fetch_id) FROM STDIN") as cp:
            for s in net.segments:
                line = ",".join(f"{x} {y}" for x, y in s.coords)
                cp.write_row((data_version, s.id, s.from_node, s.to_node, round(s.length_m, 2), s.road_type,
                              s.speed_limit_kmh, s.contraflow, s.osm_way, f"SRID=4326;LINESTRING({line})", fetch_id))
    conn.commit()


def load(conn: psycopg.Connection, data_version: str) -> Network:
    """Build and store the network of a data version from its OSM extract."""
    path, fetch_id = conn.execute(
        "SELECT path, fetch_id FROM data.osm_extract WHERE data_version = %s", (data_version,)).fetchone()
    net = build(Path(path))
    store(conn, data_version, fetch_id, net)
    return net
