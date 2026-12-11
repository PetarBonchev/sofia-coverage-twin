"""core/data/districts rules 1-5 and the examples."""
import csv
import json
from datetime import date, datetime, timezone

import pytest

from sct.data import districts
from sct.db.versions import create_version, record_fetch

T = datetime(2026, 12, 7, tzinfo=timezone.utc)
NAMES = ["Средец", "Красно село", "Възраждане", "Оборище", "Сердика", "Подуяне", "Слатина", "Изгрев",
         "Лозенец", "Триадица", "Красна поляна", "Илинден", "Надежда", "Искър", "Младост", "Студентски",
         "Витоша", "Овча купел", "Люлин", "Връбница", "Нови Искър", "Кремиковци", "Панчарево", "Банкя"]


def write(tmp_path, names=NAMES, census_names=None):
    """24 side-by-side squares 0.01° wide along latitude 42.70."""
    feats = [{"type": "Feature", "properties": {"name": f"район {n}"},
              "geometry": {"type": "Polygon", "coordinates": [[[23.0 + i * .01, 42.69], [23.01 + i * .01, 42.69],
                                                               [23.01 + i * .01, 42.71], [23.0 + i * .01, 42.71],
                                                               [23.0 + i * .01, 42.69]]]}}
             for i, n in enumerate(names)]
    b = tmp_path / "borders.geojson"
    b.write_text(json.dumps({"type": "FeatureCollection", "features": feats}), encoding="utf-8")
    c = tmp_path / "census.csv"
    with open(c, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name_bg", "residents_2021"])
        for i, n in enumerate(census_names or names):
            w.writerow([n, 1000 * (i + 1)])
    return b, c


def test_rule1_and_example_24_districts_with_counts(tmp_path):
    ds = districts.read(*write(tmp_path))
    assert len(ds) == 24
    lyulin = next(d for d in ds if d["name_bg"] == "Люлин")
    assert lyulin["name_en"] == "Lyulin" and lyulin["residents_2021"] == 19000


def test_rule1_wrong_count_stops(tmp_path):
    with pytest.raises(districts.DistrictError) as e:
        districts.read(*write(tmp_path, NAMES[:23]))
    assert e.value.code == "district_count"


def test_rule2_unmatched_name_stops_and_is_reported(tmp_path):
    census = NAMES[:-1] + ["Банкиа"]
    with pytest.raises(districts.DistrictError) as e:
        districts.read(*write(tmp_path, census_names=census))
    assert e.value.code == "district_name_mismatch"
    assert e.value.params == {"borders_only": ["Банкя"], "census_only": ["банкиа"]}


@pytest.mark.parametrize("bg, en", [
    ("Люлин", "Lyulin"), ("Младост", "Mladost"), ("Връбница", "Vrabnitsa"), ("Красна поляна", "Krasna polyana"),
    ("Овча купел", "Ovcha kupel"), ("Нови Искър", "Novi Iskar"), ("Кремиковци", "Kremikovtsi"),
    ("Панчарево", "Pancharevo"), ("София", "Sofia"), ("Щъркел", "Shtarkel"), ("Юнаци", "Yunatsi"),
])
def test_rule3_official_transliteration(bg, en):
    assert districts.transliterate(bg) == en


def test_rules4_5_point_in_district_border_and_outside(db, tmp_path):
    v = create_version(db, record_fetch(db, "osm", T), date(2026, 12, 7))
    districts.load(db, *write(tmp_path), fetched_at=T)
    ds = {r[1]: r[0] for r in db.execute("SELECT id, name_bg FROM version_district WHERE data_version = %s", (v,))}
    # Mladost square is the 15th (index 14): lon 23.14–23.15
    assert districts.district_of(db, v, 23.145, 42.70) == ds["Младост"]
    # the border between squares 0 (Средец) and 1 (Красно село) goes to the smaller id
    assert districts.district_of(db, v, 23.01, 42.70) == min(ds["Средец"], ds["Красно село"])
    assert districts.district_of(db, v, 22.5, 42.70) is None


def test_load_records_provenance_and_joins_existing_versions(db, tmp_path):
    v = create_version(db, record_fetch(db, "osm", T), date(2026, 12, 7))
    fid = districts.load(db, *write(tmp_path), fetched_at=T)
    assert db.execute("SELECT source, fetched_at FROM source_fetch WHERE id = %s", (fid,)).fetchone() == ("districts", T)
    assert db.execute("SELECT count(*), sum(residents_2021) FROM version_district WHERE data_version = %s",
                      (v,)).fetchone() == (24, sum(1000 * (i + 1) for i in range(24)))


def test_bundled_sofia_files_give_24_districts_with_the_nsi_total():
    ds = districts.read(districts.BORDERS, districts.CENSUS)
    assert len(ds) == 24
    assert sum(d["residents_2021"] for d in ds) == 1_274_290
    names = {d["name_bg"]: d["name_en"] for d in ds}
    assert names["Люлин"] == "Lyulin" and names["Младост"] == "Mladost"
    assert names["Овча купел"] == "Ovcha kupel"


def test_bundled_borders_cover_sofia_and_place_known_points(db):
    f = record_fetch(db, "osm", datetime(2026, 12, 11, tzinfo=timezone.utc), ref="t")
    v = create_version(db, f, date(2026, 12, 11))
    assert districts.ensure_loaded(db, datetime(2026, 12, 11, tzinfo=timezone.utc))
    assert not districts.ensure_loaded(db, datetime(2026, 12, 11, tzinfo=timezone.utc))   # once only
    name = lambda lon, lat: db.execute(
        "SELECT name_en FROM version_district WHERE data_version = %s AND id = %s",
        (v, districts.district_of(db, v, lon, lat))).fetchone()[0]
    assert name(23.3218, 42.6977) == "Sredets"            # city centre
    assert name(23.3757, 42.6510) == "Mladost"            # Mladost 1
    assert name(23.2470, 42.7150) == "Lyulin"
    assert districts.district_of(db, v, 22.90, 42.70) is None    # west of the municipality
    area = db.execute("SELECT sum(ST_Area(geom::geography)) / 1e6 FROM version_district WHERE data_version = %s",
                      (v,)).fetchone()[0]
    assert 1300 < area < 1380                              # Sofia Municipality ≈ 1342 km²
