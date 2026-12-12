"""coverage/view rule 2: every point of the map coloured by its time (snapping)."""
import numpy as np
import pytest

from city_db import store_test_city
from fixture_data import test_city as city, test_city_expected as expected
from sct import areas, compute, processes, scenario as S
from sct.logic import snapping as sn
from sct.worker import state as W
from test_process_jobs import run, town  # noqa: F401  (fixture)


@pytest.fixture
def state(db):
    v, _ = store_test_city(db, city())
    return db, W.load_state(db, v)


def test_rule2_each_cell_takes_the_snapped_time_at_its_centre(state):
    db, st = state
    s = S.parse(expected()["scenarios"]["empty_roads"]["scenario"])
    r = compute.run(db, st, s)
    g = areas.grid(db, st, r, cell_m=50)
    w, h = g["width"], g["height"]
    amb = areas.decode(g["time_s"]["ambulance"]).reshape(h, w)
    inside = amb != areas.OUTSIDE
    assert inside.any() and (~inside).any()                     # the town's outline cuts the bbox
    # a reached cell matches the snapping rule at its centre
    iy, ix = np.argwhere((amb != areas.OUTSIDE) & (amb != areas.NOT_REACHED))[0]
    x, y = g["origin_m"][0] + (ix + 0.5) * 50, g["origin_m"][1] - (iy + 0.5) * 50
    lon, lat = areas._TO_LONLAT.transform(x, y)
    snap = st.snapper.snap(lon, lat, r.params["max_walk"])
    want = sn.arrivals(r.graph, [snap], r.routing["ambulance"].node_time, r.seg_time, r.params)[0]
    assert amb[iy, ix] == int(np.floor(want + 0.5))
    nw, ne, se, sw = g["corners"]
    assert nw[1] > sw[1] and ne[0] > nw[0] and g["encoding"] == "uint16-le-base64"


def test_rule2_cells_far_from_any_street_are_not_reached(state):
    db, st = state
    s = S.parse({**expected()["scenarios"]["empty_roads"]["scenario"], "parameters": {"max_walk": 1}})
    g = areas.grid(db, st, compute.run(db, st, s), cell_m=50)
    amb = areas.decode(g["time_s"]["ambulance"])
    assert (amb == areas.NOT_REACHED).sum() > 0.9 * (amb != areas.OUTSIDE).sum()     # white (time-scale rule 4)


def test_areas_job_end_to_end(town):
    client, db, v, _ = town
    st, r = run(client, db, "areas", {"scenario": expected()["scenarios"]["rush_hour"]["scenario"]})
    body = r.json()
    assert st["status"] == "done" and body["data_version"] == v
    assert set(body["time_s"]) == {"ambulance", "fire"}
    assert len(areas.decode(body["time_s"]["fire"])) == body["width"] * body["height"]


def test_neighbouring_stations_cover_union_and_reuse_grid(state, monkeypatch):
    db, st = state
    original = st.stations
    g = st.graph
    a, b = g.seg_from[0], g.seg_to[0]
    stations = [dict(id=str(i), service="ambulance", crews_total=1,
                     lon=g.node_lon[i], lat=g.node_lat[i]) for i in (a, b)]
    def times(sites):
        st.stations = sites
        r = compute.run(db, st, S.parse({"weather": "clear"}))
        grid = areas.grid(db, st, r, cell_m=50)
        return areas.decode(grid["time_s"]["ambulance"]), compute.street_times_json(st, r, "ambulance")
    both, streets = times(stations)
    assert np.any(both <= 480)
    one, sa = times(stations[:1])
    two, sb = times(stations[1:])
    np.testing.assert_array_equal(both, np.minimum(one, two))
    for k in streets:
        assert streets[k] == min((t for t in (sa[k], sb[k]) if t is not None), default=None)
    st.grid_cache = None
    fresh, _ = times(stations)
    np.testing.assert_array_equal(fresh, both)
    st.stations = original


def test_compiled_arrivals_match_scalar_for_both_services(state):
    db, st = state
    r = compute.run(db, st, S.parse({"weather": "clear"}))
    snaps = [None] + [sn.Snap(i, f, 13) for i in range(st.graph.n_segments) for f in (0., .5, 1.)]
    r.seg_time[0] = np.inf
    get = sn.prepare_arrivals(st.graph, snaps, r.seg_time, r.params)
    for route in r.routing.values():
        np.testing.assert_allclose(get(route.node_time), [
            sn.arrival(st.graph, s, route.node_time, r.seg_time, r.params)[0] if s else np.inf for s in snaps])
