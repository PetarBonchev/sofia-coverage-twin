"""validation/logic rules 2, 3, 6, 7 on made-up buses."""
from datetime import date

import numpy as np
import pytest

from sct import bus_traffic as b
from sct.logic.graph import build
from sct.logic.snapping import _TO_METRIC
from sct.parameters import defaults


def test_pairs_leave_out_the_terminus_gaps_and_jumps():
    # stands 90 s at the terminus, drives 10 m/s, then a long gap, then a jump, then the end
    run = [(0, 0), (45, 0), (90, 5), (135, 450), (180, 900), (400, 1500), (445, 9000), (490, 9300), (535, 9310)]
    got = b.pairs([("v", "t", t, float(x), 0.0) for t, x in run])
    assert got[:, 0].tolist() == [135]
    assert b.pairs([("v", "t", 0, 0., 0.), ("w", "t", 45, 450., 0.)]).size == 0      # never across vehicles


def test_table_puts_a_stopped_bus_where_it_was_heading():
    g = build([(i, "none", 23.3 + i * .05, 42.7) for i in range(2)], [(1, 0, 1, 4090, "primary", None, False)])
    x, y = _TO_METRIC.transform([23.3, 23.35], [42.7, 42.7])
    at = lambda s: (x[0] + (x[1] - x[0]) * s / 4090, y[0] + (y[1] - y[0]) * s / 4090)
    t0 = 1794898800                                                                   # Tue 17 Nov 2026, 09:00 in Sofia
    s = [0, 400, 800, 800, 1200, 1600, 2000]
    out = b.table([("v", "t", t0 + 45 * i, *at(d)) for i, d in enumerate(s)], g, date(2026, 11, 17))
    assert {k[2] for k in out} == {0} and {k[5] for k in out} == {9}
    total = np.sum(list(out.values()), axis=0)
    assert total[:3] == pytest.approx([4, 180, 1.2], rel=.01)                         # first and last 200 m are out
    assert total[3] == pytest.approx(1.2 * 72, rel=.01)


def made_up(true, k=1.0, dwell=60, days=30):
    """Buses that follow the model with `true` weights, plus the same stop time per km at all hours."""
    p, names = defaults(), sorted(defaults()["base_speed_kmh"])
    out = {}
    for d in range(days):
        day = date(2026, 11, 1 + d)
        group = "sat" if day.weekday() == 5 else "sun" if day.weekday() == 6 else "weekday"
        out[str(day)] = {}
        for road in true:
            empty = 3600 / p["base_speed_kmh"][road]
            for place in range(300):
                for h in (*b.QUIET, *b.HOURS):
                    slow = empty * (1 + k * true[road] * b.congestion(p, group, h)) + dwell
                    out[str(day)][(place, 0, 0, names.index(road), b.GROUPS.index(group), h)] = [20, 20 * slow, 20, 20 * empty]
    return out


def test_fit_finds_relative_weights_and_ignores_stops():
    true = {"primary": .9, "secondary": 1.3, "tertiary": .8}                          # same average as 1.2, 1.0, 0.8
    got = b.report(made_up(true, k=.7), defaults())
    for road, w in true.items():
        assert got["fitted_road_weight"][road] == pytest.approx(w, rel=.02)
    assert got["fitted_road_weight"]["residential"] == defaults()["road_weight"]["residential"]
    e = got["check_error"]
    assert got["kept"] and e["splits"] == e["fitted_wins"] == 25 and e["fitted"] < 1 < e["current"]


def test_right_weights_are_not_replaced_and_fits_stay_bounded():
    now = {k: defaults()["road_weight"][k] for k in ("primary", "secondary", "tertiary")}
    got = b.report(made_up(now, k=.7), defaults())
    assert got["k"] == pytest.approx(.7, rel=.02)
    assert got["fitted_road_weight"] == pytest.approx(defaults()["road_weight"], rel=.01)
    wild = b.report(made_up({"primary": .1, "secondary": 3., "tertiary": .8}), defaults())["fitted_road_weight"]
    assert wild["primary"] >= .6 - 1e-9 and wild["secondary"] <= 1.5 + 1e-9
