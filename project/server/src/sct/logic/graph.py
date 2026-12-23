"""The road network as arrays, the form routing works on.

The worker keeps one Graph per data version in memory (core/stack rule 6).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np
import psycopg


@dataclass
class Graph:
    node_ids: np.ndarray          # int64, index → node id
    node_type: np.ndarray         # str, per node
    node_lon: np.ndarray
    node_lat: np.ndarray
    seg_ids: np.ndarray           # int64, index → segment id
    seg_from: np.ndarray          # node index
    seg_to: np.ndarray            # node index
    length_m: np.ndarray
    road_type: np.ndarray         # str
    speed_limit_kmh: np.ndarray   # float, nan when none
    contraflow: np.ndarray        # bool
    reverse: np.ndarray           # segment index of the opposite direction, -1 if none
    geoms: list | None = None     # shapely LineStrings in EPSG:32634 (metres); None = straight lines
    net: tuple | None = None      # the same network as sct.logic.additions edits it

    @property
    def n_nodes(self) -> int:
        return len(self.node_ids)

    @property
    def n_segments(self) -> int:
        return len(self.seg_ids)

    @cached_property
    def road_codes(self) -> tuple[list[str], np.ndarray]:
        """The road types present, and each segment's index into them."""
        types, codes = np.unique(self.road_type.astype(str), return_inverse=True)
        return types.tolist(), codes

    @cached_property
    def end_codes(self) -> tuple[list[str], np.ndarray]:
        """The node types present, and the index of each segment's end node type."""
        types, codes = np.unique(self.node_type.astype(str), return_inverse=True)
        return types.tolist(), codes[self.seg_to]

    def seg_index(self) -> dict[int, int]:
        return {int(s): i for i, s in enumerate(self.seg_ids)}


def build(nodes: list[tuple], segments: list[tuple]) -> Graph:
    """nodes: (id, node_type, lon, lat); segments: (id, from, to, length_m,
    road_type, speed_limit_kmh or None, contraflow)."""
    node_ids = np.array([n[0] for n in nodes], dtype=np.int64)
    index = {int(n): i for i, n in enumerate(node_ids)}
    seg_from = np.array([index[s[1]] for s in segments], dtype=np.int64)
    seg_to = np.array([index[s[2]] for s in segments], dtype=np.int64)
    by_pair: dict[tuple[int, int], list[int]] = {}
    for i, (a, b) in enumerate(zip(seg_from.tolist(), seg_to.tolist())):
        by_pair.setdefault((a, b), []).append(i)
    reverse = np.full(len(segments), -1, dtype=np.int64)
    for i, (a, b) in enumerate(zip(seg_from.tolist(), seg_to.tolist())):
        back = by_pair.get((b, a))
        if back:
            # parallel streets between the same two nodes: pair by same length
            reverse[i] = min(back, key=lambda j: abs(segments[j][3] - segments[i][3]))
    return Graph(
        node_ids=node_ids,
        node_type=np.array([n[1] for n in nodes], dtype=object),
        node_lon=np.array([n[2] for n in nodes], dtype=float),
        node_lat=np.array([n[3] for n in nodes], dtype=float),
        seg_ids=np.array([s[0] for s in segments], dtype=np.int64),
        seg_from=seg_from,
        seg_to=seg_to,
        length_m=np.array([s[3] for s in segments], dtype=float),
        road_type=np.array([s[4] for s in segments], dtype=object),
        speed_limit_kmh=np.array([np.nan if s[5] is None else s[5] for s in segments], dtype=float),
        contraflow=np.array([bool(s[6]) for s in segments]),
        reverse=reverse,
    )


def load(conn: psycopg.Connection, data_version: str, with_geometry: bool = True) -> Graph:
    nodes = conn.execute(
        "SELECT id, node_type, ST_X(geom), ST_Y(geom) FROM data.road_node WHERE data_version = %s ORDER BY id",
        (data_version,)).fetchall()
    segs = conn.execute(
        "SELECT id, from_node, to_node, length_m, road_type, speed_limit_kmh, contraflow FROM data.road_segment "
        "WHERE data_version = %s ORDER BY id", (data_version,)).fetchall()
    g = build(nodes, segs)
    if with_geometry:
        from shapely import from_wkb
        rows = conn.execute(
            "SELECT ST_AsBinary(ST_Transform(geom, 32634)) FROM data.road_segment WHERE data_version = %s ORDER BY id",
            (data_version,)).fetchall()
        g.geoms = list(from_wkb([bytes(r[0]) for r in rows]))
    return g


def from_test_city(city: dict) -> Graph:
    """The test city fixture as a Graph (node and segment ids are its string ids
    mapped to 0..n-1 in file order)."""
    node_num = {n["id"]: i for i, n in enumerate(city["nodes"])}
    nodes = [(node_num[n["id"]], n["node_type"], *n["geometry"]) for n in city["nodes"]]
    segs = [(i, node_num[s["from_node"]], node_num[s["to_node"]], s["length_m"], s["road_type"],
             s["speed_limit_kmh"], s["contraflow"]) for i, s in enumerate(city["segments"])]
    return build(nodes, segs)
