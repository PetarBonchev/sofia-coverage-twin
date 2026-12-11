import pytest

from sct.parameters import DAYS, PARAMETERS, ROAD_TYPES, defaults, resolve


def test_spot_values_from_specs():
    d = defaults()
    assert d["base_speed_kmh"]["primary"] == 50
    assert d["overspeed"] == 1.2
    assert d["emergency_bonus"] == 1.7
    assert d["cutoff"] == 40 * 60
    assert d["turnout_s"] == {"ambulance": 60, "fire": 80}
    assert d["max_walk"] == 750
    assert d["weather_factor"]["ice"] == 0.70
    assert d["keep_weeks"] == 8
    assert d["limit_s"]["fire"] == 600


def test_tomtom_table_is_7_by_24():
    table = defaults()["city_congestion"]
    assert tuple(table) == DAYS
    assert all(len(row) == 24 for row in table.values())
    assert table["thu"][17] == 0.87
    assert table["sun"][8] == 0.11


def test_road_type_tables_cover_every_type():
    d = defaults()
    for name in ("base_speed_kmh", "road_weight"):
        assert set(d[name]) == set(ROAD_TYPES)


def test_hour_curve_matches_table():
    curve = defaults()["hour_curve"]
    assert len(curve) == 24
    assert curve[6] == 0 and curve[7] == 0.25 and curve[12] == 1.0 and curve[20] == 0.05 and curve[23] == 0


def test_every_parameter_names_its_spec():
    for p in PARAMETERS.values():
        assert "/" in p.spec or p.spec in ("glossary",)


def test_override_merges_dicts_and_does_not_touch_defaults():
    v = resolve({"turnout_s": {"fire": 90}, "cutoff": 1800})
    assert v["turnout_s"] == {"ambulance": 60, "fire": 90}
    assert v["cutoff"] == 1800
    assert defaults()["turnout_s"]["fire"] == 80


def test_unknown_override_rejected():
    with pytest.raises(KeyError):
        resolve({"no_such_parameter": 1})
