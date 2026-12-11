"""core/data/road-network rules 1-5 and the example."""
from datetime import date, datetime, timezone

import pytest

from fixture_data import real_sample_boundary, real_sample_pbf, test_city
from osm_xml import write_osm
from sct.data import road_network as rn
from sct.sync import osm


def build(tmp_path, nodes, ways):
    return rn.build(write_osm(tmp_path / "t.osm", nodes, ways))


def n(x, y, **tags):
    return (x, y, tags)


def test_example_one_way_200m_gives_normal_and_contraflow(tmp_path):
    # A one-way street of 200 m between two intersections (each with two side streets)
    nodes = {1: n(0, 0), 2: n(200, 0), 11: n(0, 100), 12: n(0, -100), 21: n(200, 100), 22: n(200, -100)}
    ways = [(100, [1, 2], {"highway": "residential", "oneway": "yes"}),
            (101, [11, 1, 12], {"highway": "residential"}), (102, [21, 2, 22], {"highway": "residential"})]
    net = build(tmp_path, nodes, ways)
    segs = [s for s in net.segments if s.osm_way == 100]
    assert {(s.from_node, s.to_node, s.contraflow) for s in segs} == {(1, 2, False), (2, 1, True)}
    assert all(s.length_m == pytest.approx(200, abs=0.5) for s in segs)
    assert net.nodes[1].node_type == net.nodes[2].node_type == "intersection"


def test_rule1_segment_runs_between_intersections(tmp_path):
    # one way through 4 nodes; a side road joins at node 2 → split at 2 only
    nodes = {1: n(0, 0), 2: n(100, 0), 3: n(200, 0), 4: n(300, 0), 9: n(100, 100)}
    ways = [(100, [1, 2, 3, 4], {"highway": "residential"}), (101, [2, 9], {"highway": "residential"})]
    net = build(tmp_path, nodes, ways)
    pairs = {(s.from_node, s.to_node) for s in net.segments if s.osm_way == 100 and not s.contraflow}
    assert pairs == {(1, 2), (2, 1), (2, 4), (4, 2)}
    assert 3 not in net.nodes
    assert net.nodes[2].node_type == "intersection"


def test_rule2_split_where_properties_change(tmp_path):
    # same street, two ways with different speed limits, meeting end to end at 2
    nodes = {1: n(0, 0), 2: n(100, 0), 3: n(200, 0)}
    ways = [(100, [1, 2], {"highway": "primary", "maxspeed": "50"}),
            (101, [2, 3], {"highway": "primary", "maxspeed": "BG:urban"}),
            ]
    net = build(tmp_path, nodes, ways)
    assert len(net.segments) == 4
    assert {s.speed_limit_kmh for s in net.segments} == {50.0}
    assert net.nodes[2].node_type == "none"           # only two arms meet


def test_rule3_two_way_gives_two_segments(tmp_path):
    net = build(tmp_path, {1: n(0, 0), 2: n(100, 0)}, [(100, [1, 2], {"highway": "secondary"})])
    assert sorted((s.from_node, s.to_node, s.contraflow) for s in net.segments) == [(1, 2, False), (2, 1, False)]
    assert net.segments[0].coords == net.segments[1].coords[::-1]


@pytest.mark.parametrize("tags, contra_from", [
    ({"oneway": "-1"}, 1),                 # one-way against the way's direction
    ({"junction": "roundabout"}, 2),       # roundabouts are one-way
    ({"oneway": "no", "highway": "motorway"}, None),
])
def test_rule4_oneway_variants(tmp_path, tags, contra_from):
    t = {"highway": "residential", **tags}
    net = build(tmp_path, {1: n(0, 0), 2: n(100, 0)}, [(100, [1, 2], t)])
    contra = [s.from_node for s in net.segments if s.contraflow]
    assert contra == ([] if contra_from is None else [contra_from])


def test_rule5_node_types(tmp_path):
    nodes = {
        1: n(0, 0), 2: n(100, 0, highway="traffic_signals"), 3: n(200, 0, highway="crossing"),
        4: n(300, 0, highway="crossing", crossing="traffic_signals"), 5: n(400, 0),
        # roundabout ring 10-11-12 with the street joining at 10
        10: n(500, 0), 11: n(550, 50), 12: n(550, -50),
    }
    ways = [
        (100, [1, 2, 3, 4, 5, 10], {"highway": "tertiary"}),
        (101, [10, 11, 12, 10], {"highway": "tertiary", "junction": "roundabout"}),
    ]
    net = build(tmp_path, nodes, ways)
    types = {i: net.nodes[i].node_type for i in net.nodes}
    assert types[2] == "traffic_signals"
    assert types[3] == "crossing"
    assert 4 not in net.nodes or types[4] != "crossing"   # signalled crossing is not `crossing`
    assert types[10] == "roundabout"
    assert types[1] == "none"
    assert 11 not in net.nodes and 12 not in net.nodes    # ring nodes with no join are not split


def test_non_drivable_and_private_roads_are_left_out(tmp_path):
    nodes = {1: n(0, 0), 2: n(100, 0), 3: n(200, 0), 4: n(300, 0)}
    ways = [(100, [1, 2], {"highway": "footway"}), (101, [2, 3], {"highway": "service", "access": "private"}),
            (102, [3, 4], {"highway": "residential"})]
    net = build(tmp_path, nodes, ways)
    assert {s.osm_way for s in net.segments} == {102}


def test_maxspeed_parsing():
    assert rn.parse_maxspeed("30") == 30
    assert rn.parse_maxspeed("BG:urban") == 50
    assert rn.parse_maxspeed("20 mph") == pytest.approx(32.2)
    assert rn.parse_maxspeed("signals") is None


def test_test_city_rebuilt_from_osm_matches_the_fixture(tmp_path):
    c = test_city()
    x0 = min(n_["x"] for n_ in c["nodes"]); y0 = min(n_["y"] for n_ in c["nodes"])
    ids = {nd["id"]: i + 1 for i, nd in enumerate(c["nodes"])}
    tags = {"traffic_signals": {"highway": "traffic_signals"}}
    nodes = {ids[nd["id"]]: n(nd["x"] - x0, nd["y"] - y0, **tags.get(nd["node_type"], {})) for nd in c["nodes"]}
    ways = []
    for s in c["segments"]:
        if s["contraflow"] or (s["to_node"], s["from_node"]) < (s["from_node"], s["to_node"]) and not any(
                t["contraflow"] and t["from_node"] == s["to_node"] and t["to_node"] == s["from_node"] for t in c["segments"]):
            continue
        t = {"highway": s["road_type"]}
        if any(o["contraflow"] and o["from_node"] == s["to_node"] and o["to_node"] == s["from_node"] for o in c["segments"]):
            t["oneway"] = "yes"
        ways.append((len(ways) + 1, [ids[s["from_node"]], ids[s["to_node"]]], t))
    net = build(tmp_path, nodes, ways)
    assert len(net.segments) == 80
    assert sum(s.contraflow for s in net.segments) == 4
    expect = {ids[nd["id"]]: nd["node_type"] for nd in c["nodes"] if nd["node_type"] != "roundabout"}
    assert {i: net.nodes[i].node_type for i in expect} == expect


def test_real_sample_is_stored(db, tmp_path):
    ex = osm.sync(db, tmp_path, date(2026, 12, 7), source=real_sample_pbf(), boundary=real_sample_boundary(),
                  now=datetime(2026, 12, 7, tzinfo=timezone.utc))
    net = rn.load(db, ex.data_version)
    assert len(net.segments) > 1000
    count, contra, bad = db.execute(
        "SELECT count(*), count(*) FILTER (WHERE contraflow), count(*) FILTER (WHERE NOT ST_IsValid(geom)) "
        "FROM data.road_segment WHERE data_version = %s", (ex.data_version,)).fetchone()
    assert count == len(net.segments) and contra > 0 and bad == 0
    # every segment's ends exist as nodes
    missing = db.execute(
        "SELECT count(*) FROM data.road_segment s LEFT JOIN data.road_node n "
        "ON n.data_version = s.data_version AND n.id = s.to_node WHERE n.id IS NULL").fetchone()[0]
    assert missing == 0
    types = dict(db.execute("SELECT node_type, count(*) FROM data.road_node GROUP BY 1").fetchall())
    assert types.get("traffic_signals", 0) > 10 and types.get("intersection", 0) > 100
