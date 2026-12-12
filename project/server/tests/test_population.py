"""core/data/population rules 1-8 and the examples."""
from datetime import date, datetime, timezone

import numpy as np
import pytest
from pyproj import Transformer

from sct.data import districts, population as P
from sct.db.versions import create_version, record_fetch
from sct.logic.snapping import Snapper
from sct.logic.graph import from_test_city
from sct.parameters import defaults
from fixture_data import test_city
from test_districts import NAMES, write

T = datetime(2026, 12, 11, tzinfo=timezone.utc)
CURVE = defaults()["hour_curve"]


# examples: 40 residents, day_ratio 0.5
@pytest.mark.parametrize("hour, day, want", [(3, "tue", 40), (12, "tue", 20), (12, "sun", 40)])
def test_examples(hour, day, want):
    assert P.people_present(40, 0.5, hour, day, CURVE) == pytest.approx(want)


def test_rule6_default_hour_curve():
    want = [0] * 7 + [0.25, 0.6, 0.9] + [1.0] * 6 + [0.9, 0.6, 0.3, 0.15, 0.05, 0, 0, 0]
    assert CURVE == want and len(CURVE) == 24


def test_rule5_mixes_night_and_day():
    # hour 8: day_share 0.6 → 100 × (0.4 + 0.6 × 2) = 160
    assert P.people_present(100, 2.0, 8, "mon", CURVE) == pytest.approx(160)


@pytest.mark.parametrize("day", ["sat", "sun", "holiday"])
def test_rule7_weekends_and_holidays_are_night_all_day(day):
    assert all(P.day_share(h, day, CURVE) == 0 for h in range(24))


def test_rule2_scaling_hits_the_nsi_total_per_district():
    ghs = np.array([10.0, 30.0, 5.0, 5.0])
    dist = np.array([1, 1, 2, 2])
    r = P.scale(ghs, dist, {1: 80, 2: 50})
    assert r.tolist() == [20, 60, 25, 25]


def test_rule3_day_ratio_against_residents_in_the_cell():
    r = P.day_ratio(np.array([50.0, 3.0]), np.array([100.0, 0.0]))
    assert r.tolist() == [0.5, 1.0]                       # no residents → 1


def test_rules3_4_a_cell_holds_enact_day_population_at_full_day():
    # three points in one 1 km cell with 10, 30, 60 residents; ENACT day 400 → ratio 4 for each
    lon = np.array([23.3201, 23.3202, 23.3203]); lat = np.array([42.6901, 42.6901, 42.6901])
    key = P.cells_of(lon[:1], lat[:1])[0]
    res = np.array([10.0, 30.0, 60.0])
    r = P.ratios_at(lon, lat, res, {key: np.full(12, 400.0)})
    assert np.allclose(r, 4.0)
    assert (res * r[:, 0]).sum() == pytest.approx(400)
    assert np.allclose(P.ratios_at(lon, lat, res, {}), 1.0)            # outside every cell → 1


def _write_sources(tmp_path, cells_lonlat_val, enact_cells):
    to_moll = Transformer.from_crs(4326, "ESRI:54009", always_xy=True)
    g = tmp_path / "ghs.csv"
    with open(g, "w") as f:
        f.write("x_54009,y_54009,residents\n")
        for lon, lat, v in cells_lonlat_val:
            x, y = to_moll.transform(lon, lat)
            f.write(f"{x:.3f},{y:.3f},{v}\n")
    e = tmp_path / "enact.csv"
    to_laea = Transformer.from_crs(4326, 3035, always_xy=True)
    with open(e, "w") as f:
        f.write("x_3035,y_3035," + ",".join([f"d{m:02d}" for m in range(1, 13)] + [f"n{m:02d}" for m in range(1, 13)]) + "\n")
        for lon, lat, day, night in enact_cells:
            x, y = to_laea.transform(lon, lat)
            cx, cy = (np.floor(x / 1000) + 0.5) * 1000, (np.floor(y / 1000) + 0.5) * 1000
            f.write(f"{cx},{cy}," + ",".join([str(day)] * 12 + [str(night)] * 12) + "\n")
    return g, e


def test_load_rules_1_2_4_and_drop_outside(db, tmp_path):
    b, c = write(tmp_path)                 # district i: lon 23.00+i·0.01, residents 1000·(i+1) by NAMES order
    districts.load(db, b, c, T)
    v = create_version(db, record_fetch(db, "osm", T, ref="t"), date(2026, 12, 11))
    ids = dict(db.execute("SELECT name_bg, id FROM data.district").fetchall())
    first = NAMES[0]                        # square 0: residents 1000
    cells = [(23.002, 42.700, 30), (23.008, 42.700, 10),      # both in square 0 → 750 and 250
             (23.5, 42.7, 99)]                                # outside all districts (rule 5 of districts)
    cells += [(23.005 + i * .01, 42.705, 1) for i in range(1, 24)]    # one cell in every other district
    g, e = _write_sources(tmp_path, cells, [(23.002, 42.700, 60, 120)])
    P.load(db, T, g, e)
    pts = P.points(db, v)
    assert len(pts["id"]) == 25
    mine = pts["district"] == ids[first]
    assert sorted(pts["residents"][mine].round(3)) == [250, 750]
    # rules 3-4: the ENACT cell's day population (60) over the residents of the points in it
    keys = P.cells_of(pts["lon"], pts["lat"])
    enact_key = P.cells_of(np.array([23.002]), np.array([42.700]))[0]
    in_cell = sum(r for k, r in zip(keys, pts["residents"]) if k == enact_key)
    for k, r, ratio in zip(keys, pts["residents"], pts["day_ratio"][:, 0]):
        assert ratio == pytest.approx(60 / in_cell if k == enact_key else 1.0, rel=1e-4)
    present = P.present(pts, 12, 12, "tue", CURVE)
    in_enact = [p for k, p in zip(keys, present) if k == enact_key]
    assert sum(in_enact) == pytest.approx(60, rel=1e-4)
    assert not P.ensure_loaded(db, T)                         # once only


def test_bundled_files_cover_sofia(db):
    lon, lat, val = P.read_ghs()
    assert 40_000 < len(val) < 80_000 and val.min() > 0
    cells = P.read_enact()
    assert len(cells) > 1000
    r = P.ratios_at(lon, lat, val, cells)
    centre = int(np.argmin((lon - 23.3218) ** 2 + (lat - 42.6977) ** 2))
    assert (r[centre] > 1.2).all()                         # city centre: more people by day


def test_rule8_points_snap_like_any_point():
    city = test_city()
    g = from_test_city(city)
    s = Snapper(g)
    p = next(x for x in city["population_points"] if x["id"] == "p1")
    snap = s.snap(*p["geometry"], defaults()["max_walk"])
    assert snap is not None and snap.walk_m == pytest.approx(20, abs=0.5)
