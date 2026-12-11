"""Store the test city as a data version, like a real OSM sync would."""
from datetime import date, datetime, timezone

from sct.data import road_network as rn, stations as st
from sct.db.versions import create_version, record_fetch

T = datetime(2026, 12, 7, tzinfo=timezone.utc)


def store_test_city(db, city: dict, on: date = date(2026, 12, 7)) -> tuple[str, dict]:
    """Returns the data version and a map from fixture segment id to stored segment id."""
    f = record_fetch(db, "osm", T)
    v = create_version(db, f, on)
    num = {n["id"]: i + 1 for i, n in enumerate(city["nodes"])}
    net = rn.Network()
    for n in city["nodes"]:
        net.nodes[num[n["id"]]] = rn.Node(num[n["id"]], n["node_type"], *n["geometry"])
    seg_ids = {}
    for i, s in enumerate(city["segments"]):
        seg_ids[s["id"]] = i + 1
        net.segments.append(rn.Segment(i + 1, num[s["from_node"]], num[s["to_node"]], s["length_m"], s["road_type"],
                                       s["speed_limit_kmh"], s["contraflow"], [tuple(c) for c in s["geometry"]], 0))
    rn.store(db, v, f, net)
    stations = [st.Station(s["id"], s["service"], s["name"], None, *s["geometry"], s["crews_total"])
                for s in city["stations"]]
    st.store(db, v, record_fetch(db, "station_list", T), f, stations, [])
    db.commit()
    return v, seg_ids
