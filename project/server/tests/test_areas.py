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
