"""export/logic rules 1-9 and the example (P3-05)."""
import csv
import io
from datetime import datetime

import pytest

from fixture_data import test_city as city
from sct import compare as C, compute, export as X, recommend as RC, scenario as S
from test_kpis import fixture_kpi_base

VIEW = {"center": [23.32, 42.69], "zoom": 13.5, "pitch": 40, "bearing": 0, "layers": ["coverage_streets"]}
NAMES = {1: "Люлин", 2: "Младост"}


# ---- link -----------------------------------------------------------------------------

def test_rules_3_4_link_holds_scenario_version_and_view():
    sc = {"time": "2027-01-15T08:00:00+02:00", "weather": "snow", "works": [{"segment": 12, "state": "full"}]}
    url = X.make_link("http://localhost:5173/", sc, "2026-12-07", VIEW)
    assert url.startswith("http://localhost:5173/?link=")
    back = X.read_link(url)
    assert back["data_version"] == "2026-12-07" and back["view"] == VIEW
    assert back["scenario"] == S.parse(sc).to_json()
    with pytest.raises(S.ScenarioError) as e:
        X.read_link("http://x/?link=not-a-link")
    assert e.value.code == "invalid_link"


# ---- CSV ------------------------------------------------------------------------------------

def kpis_two_districts():
    area = lambda a: {"ambulance": {"reached_8": a, "reached_15": 90.0, "avg_time_s": 400, "p90_time_s": 700},
                      "fire": {"reached_10": 80.0, "buildings_10": 70.0, "avg_time_s": 300, "p90_time_s": 500},
                      "white_spot_people": 100, "people_present": 1000, "residents": 900}
    return {"city": area(60.0), "districts": {1: area(50.0), 2: area(70.0)}, "headline": {"ambulance": "reached_8",
                                                                                         "fire": "reached_10"}}


def read_csv(b: bytes):
    assert b.startswith(b"\xef\xbb\xbf")                            # rule 7: UTF-8 with BOM
    return list(csv.reader(io.StringIO(b.decode("utf-8-sig"))))


def test_rules_5_7_one_row_per_area_one_column_per_kpi():
    rows = read_csv(X.csv_bytes(kpis_two_districts(), "en", NAMES))
    assert rows[0] == ["district", "reached_8", "reached_15", "ambulance_avg_time_s", "ambulance_p90_time_s",
                       "reached_10", "buildings_10", "fire_avg_time_s", "fire_p90_time_s", "white_spot_people",
                       "people_present", "residents"]
    assert [r[0] for r in rows[1:]] == ["city", "Люлин", "Младост"]                 # Cyrillic kept
    assert rows[2][1] == "50.0"


def test_example_comparison_csv_columns():
    k = kpis_two_districts()
    b = kpis_two_districts()
    b["city"]["ambulance"]["reached_8"] = 62.5
    table = C.kpi_table({"city": k["city"], "districts": k["districts"]}, {"city": b["city"], "districts": b["districts"]})
    rows = read_csv(X.csv_bytes(table, "en", NAMES, compare=True))
    assert rows[0][:4] == ["district", "reached_8_A", "reached_8_B", "reached_8_diff"]
    assert rows[1][1:4] == ["60.0", "62.5", "-2.5"]


def test_rule7_headers_in_the_ui_language():
    assert read_csv(X.csv_bytes(kpis_two_districts(), "bg", NAMES))[0][0] == "район"


def test_rule7_a_language_without_texts_falls_back_to_english():
    assert read_csv(X.csv_bytes(kpis_two_districts(), "de", NAMES))[0][0] == "district"


def test_bulgarian_export_texts_have_the_english_keys_and_params():
    import json
    import re
    from pathlib import Path
    folder = Path(X.__file__).parent / "i18n"
    def leaves(o, p=""):
        for k, v in o.items():
            yield from (leaves(v, f"{p}{k}.") if isinstance(v, dict) else [(p + k, v)])
    en = dict(leaves(json.loads((folder / "en.json").read_text(encoding="utf-8"))))
    bg = dict(leaves(json.loads((folder / "bg.json").read_text(encoding="utf-8"))))
    assert set(bg) == set(en)
    for k, v in en.items():
        assert bg[k].strip(), k
        assert sorted(re.findall(r"\{\{(\w+)\}\}", bg[k])) == sorted(re.findall(r"\{\{(\w+)\}\}", v)), k


# ---- the test town: GeoPackage and PDF -----------------------------------------------------------

@pytest.fixture
def town(db):
    from city_db import T, store_test_city
    from sct.db.versions import record_fetch
    from sct.worker.state import load_state
    from test_recommend import add_spot
    c = city()
    v, _ = store_test_city(db, c)
    f = record_fetch(db, "districts", T)
    for d in c["districts"]:
        ring = ", ".join(f"{x} {y}" for x, y in d["geometry"][0])
        db.execute("INSERT INTO data.district (fetch_id, id, name_bg, name_en, residents_2021, geom) VALUES "
                   "(%s, %s, %s, %s, %s, ST_Multi(ST_GeomFromText(%s, 4326)))",
                   (f, d["id"], NAMES[d["id"]], d["name_en"], d["residents_2021"], f"POLYGON(({ring}))"))
    db.execute("INSERT INTO data_version_fetch (data_version, source, fetch_id) VALUES (%s, 'districts', %s)", (v, f))
    osm = db.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
    for i, n in enumerate(c["nodes"]):
        db.execute("INSERT INTO data.ideal_point (data_version, id, geom, fetch_id) "
                   "VALUES (%s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)", (v, i + 1, *n["geometry"], osm))
    db.commit()
    add_spot(db, v, "p1", 690350, 4723450)
    state = load_state(db, v)
    state.kpi = fixture_kpi_base()
    return db, state


SC = {"weather": "clear", "time": "2026-12-14T08:00:00+02:00", "parameters": {"limit_s": {"ambulance": 150}}}


def test_rules_8_9_geopackage_layers(town, tmp_path):
    import pyogrio
    db, state = town
    s = S.parse(SC)
    rec = RC.with_spots(db, state, s, RC.recommend(db, state, s, "ambulance", "add", k=1))
    r = compute.run(db, state, s)
    k = compute.kpis(db, state, r, s)
    f = tmp_path / "out.gpkg"
    f.write_bytes(X.gpkg_bytes(X.run_layers(db, state, r, s, k, rec)))
    layers = {name: kind for name, kind in pyogrio.list_layers(f)}
    assert layers == {"streets": "LineString", "buildings": "Point", "districts": "MultiPolygon", "stations": "Point",
                      "ideal_points": "Point", "real_spots": "Point"}
    meta, _, geom, fields = pyogrio.raw.read(f, layer="streets")
    assert meta["crs"] == "EPSG:4326" and len(geom) == 80
    assert list(meta["fields"]) == ["id", "road_type", "ambulance_time_s", "fire_time_s"]
    meta, _, _, fields = pyogrio.raw.read(f, layer="districts")
    names = dict(zip(meta["fields"], fields))
    assert list(names["name_bg"]) == ["Люлин", "Младост"]
    assert "ambulance_reached_2.5" in names and "fire_buildings_10" in names
    meta, _, _, fields = pyogrio.raw.read(f, layer="buildings")
    assert len(fields[0]) == 10 and "fire_time_s" in meta["fields"]
    meta, _, _, fields = pyogrio.raw.read(f, layer="real_spots")
    assert list(fields[0]) == ["p1"]
    meta, _, _, fields = pyogrio.raw.read(f, layer="stations")
    assert sorted(fields[0]) == ["a1", "f1"]


def pdf_text(b: bytes) -> str:
    from pypdf import PdfReader
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages)


def tiny_png() -> bytes:
    import struct
    import zlib
    raw = b"".join(b"\x00" + b"\x80\x80\xff" * 4 for _ in range(3))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 3, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def test_rules_1_2_pdf_sections_in_order_and_cyrillic(town):
    db, state = town
    s = S.parse(SC)
    k = compute.kpis(db, state, compute.run(db, state, s), s)
    srcs = [{"source": "osm", "fetched_at": "2026-12-07T00:00:00+00:00"}, {"source": "population", "fetched_at": None}]
    b = X.pdf_bytes("scenario", {"scenario": SC, "data_version": state.data_version, "kpis": k}, "en", tiny_png(),
                    NAMES, srcs, [{"source": "roads", "check": "length_change", "result": "pass"}],
                    now=datetime(2026, 12, 12, 10, 0, tzinfo=S.SOFIA))
    text = pdf_text(b)
    order = ["Coverage report", "Generated 2026-12-12 10:00", "Scenario", "Weather: clear", "Changed parameters: limit_s",
             "Map", "Headline KPIs", "All KPIs for the city", "KPIs per district", "Люлин", "Data sources", "osm",
             "Quality checks", "length_change"]
    pos = [text.find(x) for x in order]
    assert -1 not in pos, [x for x, q in zip(order, pos) if q < 0]
    assert pos == sorted(pos)
    assert b"DejaVuSans" in b                                      # a font with Cyrillic glyphs is embedded


def test_rule1_6_7_pdf_for_comparison_and_recommendation(town):
    db, state = town
    a = S.parse({**SC, "works": [{"segment": 1, "state": "full"}]})
    out = C.compare(db, (state, a), (state, C.twin(a)))
    text = pdf_text(X.pdf_bytes("compare", {"scenario_a": a.to_json(), "scenario_b": C.twin(a).to_json(),
                                            "data_version": state.data_version, "compare": out}, "en", None, NAMES))
    assert "Scenario A" in text and "Scenario B" in text and "A − B" in text and "No map image was sent." in text
    s = S.parse(SC)
    rec = RC.with_spots(db, state, s, RC.recommend(db, state, s, "ambulance", "add", k=1))
    k = compute.kpis(db, state, compute.run(db, state, S.parse(rec["scenario_after"])), S.parse(rec["scenario_after"]))
    text = pdf_text(X.pdf_bytes("recommend", {"scenario": SC, "data_version": state.data_version, "kpis": k,
                                              "recommendation": rec}, "en", None, NAMES))
    assert "Recommended stations" in text and "Station 1" in text and "parking" in text


def test_rule1_2_scenario_in_plain_words():
    assert X.scenario_words({"time": "2027-01-15T08:00:00+02:00"}, "en") == ["Time: 2027-01-15 08:00"]
    w = X.scenario_words({"time": "2027-01-15T08:00:00+02:00", "weather": "heavy_rain", "holiday": True,
                          "incidents": [{"location": [23.3, 42.7], "fire": 2}]}, "en")
    assert w == ["Time: 2027-01-15 08:00", "Public holiday", "Weather: heavy rain", "Incidents: 1"]
