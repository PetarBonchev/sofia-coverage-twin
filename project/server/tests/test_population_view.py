"""population/view rules 1, 2, 4, 5, 7 on the server."""
import base64

import numpy as np
import pytest

from city_db import store_test_city
from fixture_data import test_city as city
from sct import population_view as PV, scenario as S
from sct.parameters import defaults
from sct.worker import state as W
from test_kpis import fixture_kpi_base
from test_process_jobs import run, town  # noqa: F401  (fixture)

WEEKDAY_11 = "2026-12-14T11:00:00+02:00"
NIGHT_3 = "2026-12-14T03:00:00+02:00"


def decode(b64):
    return np.frombuffer(base64.b64decode(b64), dtype="<u2")


@pytest.fixture
def base(db):
    v, _ = store_test_city(db, city())
    st = W.load_state(db, v)
    b = fixture_kpi_base()
    pts = b["points"]
    n = len(pts["lon"])
    # half the points fill up by day (ratio 3), half empty out (ratio 0.2)
    pts["day_ratio"] = np.array([[3.0 if i % 2 else 0.2] * 12 for i in range(n)])
    return db, st, b


def test_rule1_people_present_follow_the_scenario_time(base):
    db, st, b = base
    p = defaults()
    day = PV.view(db, st, S.parse({"time": WEEKDAY_11}), p, base=b)
    night = PV.view(db, st, S.parse({"time": NIGHT_3}), p, base=b)
    assert not np.array_equal(decode(day["people"]["present"]), decode(night["people"]["present"]))
    # at night nobody has moved: people present are the residents (rule 2's other mode)
    assert np.array_equal(decode(night["people"]["present"]), decode(night["people"]["residents"]))


def test_rule4_a_smooth_surface_with_empty_cells_not_coloured(base):
    db, st, b = base
    g = PV.view(db, st, S.parse({"time": NIGHT_3}), defaults(), base=b)
    v = decode(g["people"]["residents"])
    assert len(v) == g["width"] * g["height"]
    assert (v == PV.EMPTY).any() and (v != PV.EMPTY).any()                 # rule 5: no people → not coloured
    # smoothing spreads people over more cells than there are points
    assert (v != PV.EMPTY).sum() > len(b["points"]["lon"])
    total = v[v != PV.EMPTY].sum() / 10
    assert total == pytest.approx(b["points"]["residents"].sum(), rel=0.15)


def test_rule5_edges_are_quantiles_fixed_per_mode(base):
    db, st, b = base
    p = defaults()
    a = PV.view(db, st, S.parse({"time": WEEKDAY_11}), p, base=b)["edges"]
    c = PV.view(db, st, S.parse({"time": NIGHT_3}), p, base=b)["edges"]
    assert a == c                                                          # the same at every hour
    for mode in ("present", "residents"):
        e = a[mode]
        assert len(e) == 11 and e == sorted(e) and e[0] >= p["population_min"]
    assert a["present"] != a["residents"]
    # each residents band holds about the same number of cells
    g = PV.view(db, st, S.parse({"time": NIGHT_3}), p, base=b)
    v = decode(g["people"]["residents"]).astype(float)
    v = v[v != PV.EMPTY] / 10
    counts = np.histogram(v, bins=a["residents"])[0]
    assert counts.min() >= 0.5 * counts.mean()


def test_rule5_every_hour_of_the_year_counts_the_same():
    w = PV.year_weights(defaults()["hour_curve"])
    assert sum(w.values()) == pytest.approx(1)
    assert w[0.0] > 2 / 7                                                  # weekends plus the weekday night hours


def test_population_job_end_to_end_with_cached_edges(town):
    client, db, v, _ = town
    st, r = run(client, db, "population", {"scenario": {"time": WEEKDAY_11}})
    body = r.json()
    assert st["status"] == "done" and body["data_version"] == v
    assert (body["month"], body["hour"], body["day_type"]) == (12, 11, "mon")
    assert set(body["people"]) == {"present", "residents"} and set(body["edges"]) == {"present", "residents"}
    assert db.execute("SELECT count(*) FROM result_cache WHERE process = 'population_bands'").fetchone()[0] == 1
    _, r2 = run(client, db, "population", {"scenario": {"time": NIGHT_3}})
    assert r2.json()["edges"] == body["edges"]
