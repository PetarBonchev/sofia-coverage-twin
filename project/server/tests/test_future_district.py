"""future-district/data rules 1-14 and the example (P2-06)."""
import numpy as np
import pytest
from pyproj import Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely.geometry import LineString, box

from fixture_data import test_city as city
from sct import scenario as S
from sct.data import presets as PR
from sct.logic import additions as A
from sct.logic import graph as G
from sct.parameters import defaults

P = defaults()
TO_LONLAT = Transformer.from_crs("EPSG:32634", "EPSG:4326", always_xy=True)
TO_METRIC = Transformer.from_crs("EPSG:4326", "EPSG:32634", always_xy=True)


def lonlat(x, y):
    return list(TO_LONLAT.transform(x, y))


def city_inputs(c=None, **over) -> PR.Inputs:
    """The test town (a 5 × 5 grid, 200 m apart, x 690000-690800, y 4723000-4723800) in metres."""
    c = c or city()
    nodes = {n["id"]: (n["node_type"], n["x"], n["y"]) for n in c["nodes"]}
    segs = [{"id": i, "from": s["from_node"], "to": s["to_node"], "length_m": s["length_m"],
             "road_type": s["road_type"], "speed_limit_kmh": s["speed_limit_kmh"], "contraflow": s["contraflow"],
             "line": LineString([nodes[s["from_node"]][1:], nodes[s["to_node"]][1:]])}
            for i, s in enumerate(c["segments"])]
    b, pp = c["buildings"], c["population_points"]
    kw = dict(b_type=np.array([x["building_type"] for x in b], dtype=object), b_levels=np.full(len(b), np.nan),
              b_start=[None] * len(b), b_foot=np.full(len(b), 100.0), b_x=np.array([x["x"] for x in b]),
              b_y=np.array([x["y"] for x in b]), p_res=np.array([x["residents"] for x in pp], dtype=float),
              p_day=np.array([[x["day_ratio"]] * 12 for x in pp]), p_x=np.array([x["x"] for x in pp]),
              p_y=np.array([x["y"] for x in pp]), nodes=nodes, segments=segs)
    kw.update(over)
    return PR.Inputs(**kw)


# ---- rules 1, 4-6: copying a square ----------------------------------------

def test_rules_1_6_copy_cuts_roads_at_the_edge_into_gates():
    sq = box(690300, 4723300, 690500, 4723500)         # around the centre node (690400, 4723400)
    c = PR.copy_square(city_inputs(), sq, "block_quarter", P)
    assert len(c["gates"]) == 4                       # one per arm of the crossing
    assert len(c["segments"]) == 8                    # 4 arms, both directions
    assert all(s[2] == pytest.approx(100) for s in c["segments"])     # cut halfway along 200 m
    gates = sorted((c["nodes"][g][1], c["nodes"][g][2]) for g in c["gates"])
    assert gates == [(-100, 0), (0, -100), (0, 100), (100, 0)]        # relative to the square's centre
    assert all(c["nodes"][g][0] == "none" for g in c["gates"])


def test_rules_4_5_population_keeps_residents_and_day_ratio():
    sq = box(690400, 4723200, 690600, 4723400)
    c = PR.copy_square(city_inputs(), sq, "single_block", P)
    assert c["population"] == [[600.0, [2.0] * 12, 0.0, 80.0]]       # p4 at (690500, 4723380), centre (690500, 4723300)
    assert (c["residents"], c["buildings"], c["area_m2"]) == (600.0, 1, 40000.0)


def test_road_grid_drops_buildings():
    c = PR.copy_square(city_inputs(), box(690000, 4723000, 690800, 4723800), "road_grid", P, drop_buildings=True)
    assert c["building_list"] == [] and c["population"] == [] and len(c["segments"]) > 0


# ---- rule 3: choosing the real area ------------------------------------------

def test_rule3_3_closest_to_the_median_in_residents_and_buildings():
    st = {"residents": np.array([100., 500., 900., 5000.]), "buildings": np.array([1., 5., 9., 50.])}
    assert PR.choose(st, np.array([0, 1, 2]))[0] == 1
    assert PR.choose(st, np.array([], dtype=int)) == []


def _dense_square(types, levels=10.0):
    """Buildings and residents in one 500 m square at x 700000-700500, y 4700000-4700500."""
    n = len(types)
    xs = 700050 + 40 * np.arange(n)
    return city_inputs(b_type=np.array(types, dtype=object), b_levels=np.full(n, levels), b_start=[None] * n,
                       b_foot=np.full(n, 1000.0), b_x=xs, b_y=np.full(n, 4700250.0),
                       p_res=np.array([4000.0]), p_day=np.ones((1, 12)), p_x=np.array([700250.0]),
                       p_y=np.array([4700250.0]), nodes={}, segments=[])


def _matches(inp, t):
    c = P["preset_criteria"][t]
    g = PR.grid_for(inp, c["size_m"])
    st = PR.stats(inp, g, P, PR.degurba(inp.p_x, inp.p_y, inp.p_res, P))
    return np.flatnonzero(PR.match(st, c, c["size_m"], P, P["preset_criteria"]))


def test_rule3_block_quarter_density_share_and_height():
    assert len(_matches(_dense_square(["apartments"] * 10), "block_quarter")) == 1     # 16,000/km², 10 levels
    assert len(_matches(_dense_square(["apartments"] * 10, levels=5), "block_quarter")) == 0   # too low
    assert len(_matches(_dense_square(["office"] * 10), "block_quarter")) == 0             # not residential


def test_rule3_untagged_buildings_must_not_dominate_the_floor_area():
    assert len(_matches(_dense_square(["apartments"] * 6 + ["yes"] * 4), "block_quarter")) == 1
    assert len(_matches(_dense_square(["apartments"] * 4 + ["yes"] * 6), "block_quarter")) == 0


def test_rule3_default_levels_when_untagged():
    lev = PR.levels(np.array(["house", "apartments", "shed"], dtype=object), np.array([np.nan, np.nan, 3.0]), P)
    assert lev.tolist() == [2, 6, 3]


def test_rule3_degurba_centre_cluster_rural():
    xs, ys, res = [], [], []
    for i in range(8):                                 # 8 × 8 km at 2,000/km²: 128,000 → urban centre
        for j in range(8):
            xs.append(700500 + i * 1000); ys.append(4700500 + j * 1000); res.append(2000)
    for i in range(4):                                 # 4 × 4 km at 400/km²: 6,400 → urban cluster
        for j in range(4):
            xs.append(720500 + i * 1000); ys.append(4700500 + j * 1000); res.append(400)
    xs.append(730500); ys.append(4710500); res.append(400)        # alone: rural
    of = PR.degurba(np.array(xs, float), np.array(ys, float), np.array(res, float), P)
    assert of(np.array([703000., 721000., 730500.]), np.array([4703000., 4701000., 4710500.])).tolist() == [2, 1, 0]


def test_rule3_park_roads_only_on_its_edges():
    inp = city_inputs(green=box(689900, 4722900, 690900, 4723900))
    c = P["preset_criteria"]["park"]
    assert PR.geometric_ok(inp, box(690000, 4723000, 690200, 4723200), c, P)      # streets on the edges only
    assert not PR.geometric_ok(inp, box(690000, 4723000, 690400, 4723400), c, P)  # a street through it
    assert not PR.geometric_ok(city_inputs(), box(690000, 4723000, 690200, 4723200), c, P)   # not green


def test_rule3_new_complex_has_few_gates():
    c = P["preset_criteria"]["new_complex"]
    assert not PR.geometric_ok(city_inputs(), box(690300, 4723300, 690500, 4723500), c, P)    # 4 gates
    assert PR.geometric_ok(city_inputs(), box(691000, 4723000, 691500, 4723500), c, P)        # none


def test_rule2_one_preset_per_type_from_build_all():
    inp = _dense_square(["apartments"] * 10)
    got = PR.build_all(inp, P)
    assert set(got) <= set(P["preset_criteria"])
    assert got["block_quarter"]["buildings"] == 10 and got["block_quarter"]["residents"] == 4000


# ---- rules 7-12: placing and connecting ----------------------------------------

def plus_preset(arm=150.0, houses=True) -> dict:
    """A crossing with 4 arms; its gates are the arm ends."""
    nodes = [["intersection", 0, 0], ["none", -arm, 0], ["none", arm, 0], ["none", 0, arm], ["none", 0, -arm]]
    segs = []
    for k in range(1, 5):
        a, b = nodes[0][1:], nodes[k][1:]
        segs += [[0, k, arm, "residential", None, False, [a, b]], [k, 0, arm, "residential", None, False, [b, a]]]
    return {"type": "block_quarter", "nodes": nodes, "gates": [1, 2, 3, 4], "segments": segs,
            "building_list": [["apartments", 8, 500, 50, 50]] if houses else [],
            "population": [[300.0, [1.5] * 12, 50, 50]] if houses else [], "residents": 300, "buildings": 1}


def place(x, y, rot=0, t="block_quarter"):
    return {"kind": "preset", "type": t, "location": lonlat(x, y), "rotation": rot}


def town() -> G.Graph:
    return G.from_test_city(city())


def reachable(g: G.Graph, a: int, b: int) -> bool:
    m = coo_matrix((np.ones(g.n_segments), (g.seg_from, g.seg_to)), shape=(g.n_nodes, g.n_nodes))
    _, lab = connected_components(m, directed=False)
    return lab[a] == lab[b]


def test_example_three_gates_connected_one_reported():
    # centre east of the town: the west gate lies on the street y = 4723400, north and south are 100 m
    # from the street x = 690800, east is 250 m off
    g = town()
    r = A.apply(g, [place(690900, 4723400)], {"block_quarter": plus_preset()}, P)
    assert [n["code"] for n in r.notices] == ["gate_unconnected"]
    assert r.notices[0]["params"] == {"addition": 0, "gate": 1}            # the east gate
    ids, fr, to = r.graph.node_ids, r.graph.seg_from, r.graph.seg_to
    preset = {-1, -2, -3, -4, -5}
    access = [k for k in range(r.graph.n_segments) if ids[fr[k]] in preset and ids[to[k]] not in preset]
    assert len(access) == 3                                                 # 3 access roads
    assert set(r.graph.road_type[access]) == {"residential"}
    centre = int(np.flatnonzero(r.graph.node_ids == -1)[0])
    assert reachable(r.graph, 0, centre)


def test_map_output_roads_access_roads_and_gates():
    """For the map: each added street once, the access roads of rule 9 marked, every gate with its state."""
    r = A.apply(town(), [place(690900, 4723400)], {"block_quarter": plus_preset()}, P)
    links = [x for x in r.roads if x["link"]]
    assert len(links) == 3 and all(x["road_type"] == "residential" and x["addition"] == 0 for x in links)
    assert all(len(x["line"]) >= 2 for x in r.roads)
    own = [x for x in r.roads if not x["link"]]
    assert len(own) == 4                                     # the plus: four arms, each street once
    assert [(g["gate"], g["connected"]) for g in r.gates] == [(0, True), (1, False), (2, True), (3, True)]
    east = r.gates[1]
    assert east["lon"] > r.gates[0]["lon"]


def test_additions_job_gives_the_map_output(db):
    from city_db import store_test_city
    from sct import processes as Pr
    v, _ = store_test_city(db, city())
    f = db.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
    db.execute("INSERT INTO data.building (data_version, id, building_type, levels, footprint_m2, geom, fetch_id) "
               "VALUES (%s, 'w1', 'apartments', 10, 800, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)",
               (v, *lonlat(690100, 4723100), f))
    PR.load(db, v, P)
    db.commit()
    ctx = Pr.Context(conn=db, data_version=v, report=lambda *_: None)
    out = Pr._additions({"scenario": {"weather": "clear", "additions": [place(690900, 4723400, t="single_block")]}}, ctx)
    assert out["roads"] and out["gates"] and all(set(g) == {"addition", "gate", "lon", "lat", "connected"} for g in out["gates"])
    assert out["buildings"][0]["addition"] == 0 and len(out["buildings"][0]["location"]) == 2
    assert Pr._additions({"scenario": {"weather": "clear"}}, ctx)["roads"] == []


def test_rule10_split_point_becomes_an_intersection_and_lengths_add_up():
    g = town()
    r = A.apply(g, [place(690900, 4723400)], {"block_quarter": plus_preset()}, P)
    new_types = [t for i, t in zip(r.graph.node_ids, r.graph.node_type) if i < 0]
    assert new_types.count("intersection") == 1 + 3        # the preset's own centre + 3 split points
    assert len(r.parts) == 6                                # 3 streets split, both directions each
    idx = r.graph.seg_index()
    for root, pieces in r.parts.items():
        assert len(pieces) == 2
        assert sum(r.graph.length_m[idx[q]] for q in pieces) == pytest.approx(g.length_m[g.seg_index()[root]])


def test_rule8_real_roads_under_a_preset_stay():
    g = town()
    r = A.apply(g, [place(690400, 4723400)], {"block_quarter": plus_preset()}, P)
    assert set(g.seg_ids.tolist()) <= set(r.graph.seg_ids.tolist())
    assert r.graph.n_segments > g.n_segments


def test_rule7_rotation_moves_everything_together():
    g = town()
    c = plus_preset()
    a = A.apply(g, [place(695000, 4723400, 0)], {"block_quarter": c}, P)
    b = A.apply(g, [place(695000, 4723400, 90)], {"block_quarter": c}, P)
    xy = lambda r, i: TO_METRIC.transform(r.graph.node_lon[r.graph.node_ids == i][0],
                                          r.graph.node_lat[r.graph.node_ids == i][0])
    gate_east = -3                                          # node ids: centre -1, west -2, east -3
    assert xy(a, gate_east) == pytest.approx((695150, 4723400), abs=0.01)
    assert xy(b, gate_east) == pytest.approx((695000, 4723250), abs=0.01)    # 90° clockwise: east → south
    bx = lambda r: TO_METRIC.transform(r.buildings[0]["lon"], r.buildings[0]["lat"])
    assert bx(a) == pytest.approx((695050, 4723450), abs=0.01)
    assert bx(b) == pytest.approx((695050, 4723350), abs=0.01)
    assert b.population[0]["residents"] == 300 and b.population[0]["day_ratio"] == [1.5] * 12     # rule 5


def test_rules_11_12_far_away_preset_is_unreachable():
    r = A.apply(town(), [place(699000, 4723400)], {"block_quarter": plus_preset()}, P)
    codes = [n["code"] for n in r.notices]
    assert codes.count("gate_unconnected") == 4 and codes[-1] == "addition_unreachable"


def test_rule9_gate_joins_a_road_added_earlier():
    # the second crossing is 350 m east of the first: its west gate is 50 m from the first one's east gate
    pr = {"block_quarter": plus_preset()}
    r = A.apply(town(), [place(690900, 4723400), place(691250, 4723400)], pr, P)
    second = [n for n in r.notices if n["params"]["addition"] == 1]
    assert {"code": "addition_unreachable", "message_key": "notice.addition_unreachable",
            "params": {"addition": 1}} not in second
    x, y = TO_METRIC.transform(r.graph.node_lon, r.graph.node_lat)
    centre2 = int(np.argmin(np.hypot(x - 691250, y - 4723400)))
    assert reachable(r.graph, 0, centre2)


def test_rule9_radius_is_a_parameter():
    r = A.apply(town(), [place(690900, 4723400)], {"block_quarter": plus_preset()}, {**P, "gate_radius": 40})
    assert [n["code"] for n in r.notices] == ["gate_unconnected"] * 3     # only the west gate, on a street


def test_preset_not_in_this_data_version():
    with pytest.raises(S.ScenarioError) as e:
        A.apply(town(), [place(690900, 4723400, t="park")], {}, P)
    assert e.value.code == "preset_not_available"


def test_works_on_a_split_street_cover_both_pieces():
    g = town()
    r = A.apply(g, [place(690900, 4723400)], {"block_quarter": plus_preset()}, P)
    root = next(iter(r.parts))
    s = S.parse({"works": [{"segment": root, "state": "full"}]})
    cond = S.conditions(s, "clear", r.graph, P, parts=r.parts)
    idx = r.graph.seg_index()
    assert {idx[q] for q in r.parts[root]} <= set(cond.works)


# ---- rules 13-14: single buildings and drawn roads ----------------------------------

def test_rule13_single_building():
    s = S.parse({"additions": [{"kind": "building", "location": lonlat(690100, 4723100), "building_type": "house",
                                "residents": 4}]})
    r = A.apply(town(), s.additions, {}, P)
    assert r.buildings[0]["building_type"] == "house" and r.population[0]["residents"] == 4
    assert r.graph.n_segments == town().n_segments and r.notices == []


def test_rule14_drawn_road_ends_connect_like_gates():
    s = S.parse({"additions": [{"kind": "road", "road_type": "tertiary",
                                "line": [lonlat(690850, 4723300), lonlat(691500, 4723300)]}]})
    r = A.apply(town(), s.additions, {}, P)
    assert [n["code"] for n in r.notices] == ["gate_unconnected"] and r.notices[0]["params"]["gate"] == 1
    assert "tertiary" in set(r.graph.road_type.tolist())
    end = int(np.flatnonzero(r.graph.node_ids == -2)[0])
    assert reachable(r.graph, 0, end)


# ---- the scenario field -------------------------------------------------------------

def test_additions_are_checked_when_parsed():
    s = S.parse({"additions": [{"kind": "preset", "type": "park", "location": [23.3, 42.7], "rotation": 450}]})
    assert s.additions == [{"kind": "preset", "type": "park", "location": [23.3, 42.7], "rotation": 90.0}]
    for bad, code in (({"kind": "tower"}, "invalid_addition"),
                      ({"kind": "preset", "type": "castle", "location": [23.3, 42.7]}, "invalid_preset_type"),
                      ({"kind": "preset", "type": "park", "location": [500, 42.7]}, "invalid_location"),
                      ({"kind": "road", "road_type": "residential", "line": [[23.3, 42.7]]}, "invalid_addition"),
                      ({"kind": "building", "location": [23.3, 42.7], "building_type": "house", "residents": -1},
                       "invalid_number")):
        with pytest.raises(S.ScenarioError) as e:
            S.parse({"additions": [bad]})
        assert e.value.code == code


# ---- the database and a coverage run ----------------------------------------------

def test_presets_stored_per_data_version_and_used_by_coverage(db):
    from city_db import store_test_city
    from sct import compute
    from sct.worker.state import load_state
    v, _ = store_test_city(db, city())
    f = db.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
    db.execute("INSERT INTO data.building (data_version, id, building_type, levels, footprint_m2, geom, fetch_id) "
               "VALUES (%s, 'w1', 'apartments', 10, 800, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)",
               (v, *lonlat(690100, 4723100), f))
    got = PR.load(db, v, P)
    assert "single_block" in got                      # one 10-level block with streets around it
    assert {"type": "single_block", "residents": 0.0, "buildings": 1, "area_m2": 40000.0,
            "approximate": False} in PR.summary(db, v)
    assert len(got) > 1                               # Q7: more types by the fallback, where they fit
    assert [t for t, c in got.items() if not c["approximate"]] == ["single_block"]
    state = load_state(db, v)
    s = S.parse({"weather": "clear", "additions": [place(690900, 4723400, t="single_block")]})
    r = compute.run(db, state, s)
    times = compute.street_times_json(state, r, "ambulance")
    assert len(times) > state.graph.n_segments
    assert any(int(k) < 0 and t is not None for k, t in times.items())


# ---- Q7: sparse OSM tags --------------------------------------------------------------

def test_q7_yes_in_residential_land_use_is_residential_by_size():
    inp = _dense_square(["yes"] * 10)
    inp.b_foot[:5] = 100.0                              # 5 small, 5 large
    inp.b_resland = np.array([True] * 8 + [False] * 2)
    t = PR.effective_types(inp, P)
    assert t.tolist() == ["house"] * 5 + ["apartments"] * 3 + ["yes"] * 2


def test_q7_height_from_buildings_that_have_levels():
    types = ["apartments"] * 10
    inp = _dense_square(types, levels=np.nan)
    inp.b_levels[:3] = 12.0                             # only 3 tagged, all tall
    c = P["preset_criteria"]["block_quarter"]
    g = PR.grid_for(inp, c["size_m"])
    st = PR.stats(inp, g, P, PR.degurba(inp.p_x, inp.p_y, inp.p_res, P))
    assert np.nanmax(st["median_levels"]) == 12          # not the default 6 of the untagged ones
    inp.b_levels[2] = np.nan                            # 2 tagged: too few, the defaults decide
    st = PR.stats(inp, g, P, PR.degurba(inp.p_x, inp.p_y, inp.p_res, P))
    assert np.nanmax(st["median_levels"]) == 6


def test_q7_fallback_takes_the_square_meeting_most_criteria_and_marks_it():
    # 5-level blocks at 16,000/km²: no type matches fully. new_complex meets 4 of 5 (all but density),
    # block_quarter 2 of 3 (not the height): the square goes to new_complex, marked approximate
    inp = _dense_square(["apartments"] * 10, levels=5)
    got = PR.build_all(inp, P)
    assert got["new_complex"]["approximate"] is True and got["new_complex"]["buildings"] == 10
    assert "block_quarter" not in got                   # the one square is taken: presets are unique


def test_q7_presets_never_share_a_square():
    from shapely.geometry import box as bx
    inp = city_inputs()
    got = PR.build_all(inp, P)
    squares = []
    for c in got.values():
        x, y = TO_METRIC.transform(*c["source_centre"])
        h = c["size_m"] / 2 - 0.1                    # centres come back from lon/lat with float noise
        squares.append(bx(x - h, y - h, x + h, y + h))
    for i, a in enumerate(squares):
        for b in squares[i + 1:]:
            assert a.intersection(b).area < 1
