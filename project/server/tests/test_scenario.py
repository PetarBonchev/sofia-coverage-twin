"""scenarios/data: fields, defaults, rules 1-4 and the example."""
from datetime import datetime

import pytest

from fixture_data import test_city
from sct import scenario as S
from sct.logic import graph as G
from sct.parameters import defaults

NOW = datetime(2026, 12, 11, 20, 37, tzinfo=S.SOFIA)


def test_empty_scenario_is_valid_with_defaults():
    s = S.parse({}, now=NOW)
    assert s.time == datetime(2026, 12, 11, 20, tzinfo=S.SOFIA)        # now, to the hour
    assert (s.holiday, s.weather, s.works, s.stations, s.additions, s.incidents, s.parameters) == \
        (False, "live", [], [], [], [], {})
    assert not s.has_changes()


def test_example_scenario():
    s = S.parse({"time": "2027-01-15T08:00:00+02:00", "weather": "snow",
                 "works": [{"segment": 42, "state": "full", "direction": "both"}],
                 "incidents": [{"location": [23.32, 42.69], "ambulance": 0, "fire": 2}]})
    assert (s.day_type, s.hour, s.month, s.weather) == ("fri", 8, 1, "snow")
    assert s.works == [S.Works(42, "full", "both")]
    assert s.incidents == [S.Incident((23.32, 42.69), 0, 2)]
    assert s.has_changes()


def test_rule1_day_type_and_holiday():
    assert S.parse({"time": "2026-12-14T10:00:00+02:00"}).day_type == "mon"
    assert S.parse({"time": "2026-12-14T10:00:00+02:00", "holiday": True}).day_type == "holiday"
    # time given in UTC is read in Sofia time: 23:30 UTC Sunday is Monday 01:30 in Sofia
    s = S.parse({"time": "2026-12-13T23:30:00+00:00"})
    assert (s.day_type, s.hour) == ("mon", 1)


def test_rules2_3_month_and_season():
    p = defaults()
    s = S.parse({"time": "2026-07-20T08:00:00+03:00"})
    assert s.month == 7 and s.season(p) == "summer"
    assert S.parse({"time": "2026-12-28T08:00:00+02:00"}).season(p) == "winter_holidays"
    assert S.parse({"time": "2026-10-01T08:00:00+03:00"}).season(p) == "normal"


def test_rule4_incidents_keep_list_order():
    s = S.parse({"incidents": [{"location": [23.1, 42.1], "fire": 1}, {"location": [23.2, 42.2], "ambulance": 1}]},
                now=NOW)
    assert [i.location for i in s.incidents] == [(23.1, 42.1), (23.2, 42.2)]


@pytest.mark.parametrize("body, code", [
    ({"weather": "hail"}, "invalid_weather"),
    ({"time": "tomorrow"}, "invalid_time"),
    ({"works": [{"segment": 1, "state": "closed"}]}, "invalid_works"),
    ({"stations": [{"action": "add", "service": "police", "location": [23, 42]}]}, "invalid_service"),
    ({"stations": [{"action": "set_crews", "id": "a01", "crews": 1, "busy": 2}]}, "busy_over_crews"),
    ({"stations": [{"action": "fly"}]}, "invalid_station_change"),
    ({"incidents": [{"location": [23, 42]}]}, "incident_needs_crews"),
    ({"incidents": [{"location": [999, 42], "fire": 1}]}, "invalid_location"),
    ({"parameters": {"warp": 9}}, "unknown_parameter"),
    ({"colour": "red"}, "unknown_field"),
])
def test_invalid_input_has_a_code(body, code):
    with pytest.raises(S.ScenarioError) as e:
        S.parse(body, now=NOW)
    assert e.value.code == code


BASE = [{"id": "a01", "service": "ambulance", "lon": 23.33, "lat": 42.70, "crews_total": 2},
        {"id": "f01", "service": "fire", "lon": 23.32, "lat": 42.70, "crews_total": 2}]


def test_station_changes_in_order():
    s = S.parse({"stations": [
        {"action": "add", "service": "ambulance", "location": [23.30, 42.65], "crews": 3},
        {"action": "move", "id": "f01", "location": [23.40, 42.71]},
        {"action": "set_crews", "id": "a01", "crews": 4, "busy": 3},
        {"action": "add", "service": "fire", "location": [23.25, 42.68]},
        {"action": "remove", "id": "new2"},
    ]}, now=NOW)
    got = {e.id: (e.service, e.lon, e.lat, e.crews_total, e.crews_free) for e in S.apply_stations(BASE, s.stations)}
    assert got == {"a01": ("ambulance", 23.33, 42.70, 4, 1), "f01": ("fire", 23.40, 42.71, 2, 2),
                   "new1": ("ambulance", 23.30, 42.65, 3, 3)}


def test_no_changes_every_crew_free_and_unknown_station():
    assert [e.crews_free for e in S.apply_stations(BASE, [])] == [2, 2]
    with pytest.raises(S.ScenarioError) as e:
        S.apply_stations(BASE, [S.StationChange("remove", id="zz")])
    assert e.value.code == "station_not_found"


def test_conditions_from_a_scenario():
    g = G.from_test_city(test_city())
    s = S.parse({"time": "2026-08-03T17:00:00+03:00", "works": [{"segment": 0, "state": "partial", "direction": "both"}]})
    c = S.conditions(s, "rain", g, defaults())
    assert (c.day, c.hour, c.season, c.weather) == ("mon", 17, "summer", "rain")
    assert c.works == {0: "partial", int(g.reverse[0]): "partial"}
    with pytest.raises(S.ScenarioError):
        S.conditions(S.parse({"works": [{"segment": 99999, "state": "full"}]}, now=NOW), "clear", g, defaults())


def test_parameters_override_and_cache_key():
    s = S.parse({"parameters": {"cutoff": 1800}}, now=NOW)
    assert s.params()["cutoff"] == 1800 and s.params()["overspeed"] == 1.2
    a, b = S.parse({}, now=NOW), S.parse({}, now=NOW)
    assert a.key("2026-12-07") == b.key("2026-12-07") != a.key("2026-12-14")
    assert a.key("v") != s.key("v")


@pytest.mark.parametrize("field", ["works", "stations", "incidents"])
def test_lists_in_a_scenario_are_checked(field):
    assert getattr(S.parse({field: None}), field) == []
    for bad in ([1], "x", {"a": 1}):
        with pytest.raises(S.ScenarioError):
            S.parse({field: bad})
