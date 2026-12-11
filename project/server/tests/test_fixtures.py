"""The fixtures load and match quality/fixtures rule 1."""
from collections import Counter

import osmium

from fixture_data import real_sample_pbf, recorded, test_city, test_city_expected


def test_test_city_shape():
    c = test_city()
    assert len(c["nodes"]) == 25
    assert len(c["segments"]) == 80                      # 40 street pieces, both directions
    assert sum(s["contraflow"] for s in c["segments"]) == 4  # one one-way street of 4 blocks
    types = Counter(n["node_type"] for n in c["nodes"])
    assert types["traffic_signals"] == 2 and types["roundabout"] == 1
    assert {(s["service"], s["crews_total"]) for s in c["stations"]} == {("ambulance", 2), ("fire", 2)}
    assert len(c["districts"]) == 2
    for d in c["districts"]:
        assert d["residents_2021"] == sum(p["residents"] for p in c["population_points"] if p["district"] == d["id"])
    assert all(p["residents"] % 100 == 0 and p["day_ratio"] > 0 for p in c["population_points"])


def test_expected_answers_are_stored_with_the_city():
    e = test_city_expected()
    assert set(e["scenarios"]) == {"empty_roads", "rush_hour", "incident_then_coverage"}
    empty = e["scenarios"]["empty_roads"]
    # the spec's example: ambulance from the north-west corner reaches the south-east corner
    assert empty["node_time_s"]["ambulance"]["n44"] == 206.0
    assert empty["point_time_s"]["ambulance"]["p9"] == "unreachable"
    assert empty["building_time_s"]["fire"]["b10"] == "unreachable"
    d = e["scenarios"]["incident_then_coverage"]["dispatch"][0]
    assert d["fire"]["missing"] == 1 and d["fire"]["full_arrival_s"] is None


def test_real_sample_is_readable():
    counts = Counter()

    class H(osmium.SimpleHandler):
        def way(self, w):
            if "highway" in w.tags:
                counts["roads"] += 1
            if "building" in w.tags:
                counts["buildings"] += 1

    H().apply_file(str(real_sample_pbf()))
    assert counts["roads"] > 500 and counts["buildings"] > 1000


def test_recorded_responses():
    f = recorded("open_meteo_forecast")
    assert len(f["hourly"]["time"]) == 7 * 24
    assert set(f["hourly"]) >= {"temperature_2m", "precipitation", "snow_depth", "weather_code"}
    a = recorded("open_meteo_archive")
    assert len(a["hourly"]["time"]) == 14 * 24
    assert recorded("routes_api_compute_routes")["calls"][0]["response"]["routes"][0]["duration"].endswith("s")
