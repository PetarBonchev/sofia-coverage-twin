import pytest

from sct import validation as v
from sct.logic.graph import build
from sct.parameters import defaults


def test_car_routing_and_report():
    graph = build([(i, "none", 23.3 + i * .01, 42.7) for i in range(3)],
                  [(1, 0, 1, 1000, "primary", None, False),
                   (2, 1, 2, 1000, "primary", None, False),
                   (3, 0, 2, 10, "primary", None, True)])
    t = dict(start=[23.302, 42.7], end=[23.318, 42.7], real=100,
             departure="2026-12-14T08:00:00+02:00", check=True)
    data = v.measure(graph, [t], {})
    assert data[0]["ours"] == pytest.approx(1600 / (50 / 3.6) * (1 + .73 * 1.2), rel=.002)
    report = v.report(data)
    assert report["median"] == report["by_hour"]["08:00"]["p90"]
    assert report["by_road"]["primary"]["n"] == 1


def test_calibration_keeps_only_strict_check_improvement(db):
    trips = [{"check": b} for b in (True, False)]
    def score(graph, rows, params):
        x = params.get("scale", 1)
        return [dict(error=abs(x - (2 if r["check"] else 3))) for r in rows]

    for x, kept in [(2, True), (3, False), (2, False)]:
        def fit(graph, rows):
            assert rows == [{"check": False}]
            return {"scale": x}
        assert v.calibrate(db, "v", None, trips, fit, score)["kept"] == kept
        assert v.kept(db, "v") == {"scale": 2}
    assert len(v.history(db)) == 3


def test_fit_is_bounded_and_only_tunes_shared_parameters():
    def score(graph, rows, params):
        assert set(params) == {"base_speed_kmh", "city_congestion", "season_factor", "road_weight"}
        return [{"error": abs(params["base_speed_kmh"]["primary"] - 55)}]
    got = v.fit(None, [], score)
    for k in ("road_weight", "season_factor", "base_speed_kmh"):
        for name, value in got[k].items():
            assert .7 <= value / defaults()[k][name] <= 1.3
