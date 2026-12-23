"""Exporting results (export/logic): PDF report, link, CSV and GeoPackage.

Exports are files for people, so unlike the API they carry a language: their
texts come from sct/i18n/<lang>.json (English is the fallback).
"""
from __future__ import annotations

import base64
import csv
import io
import json
import sqlite3
import struct
import tempfile
import zlib
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import numpy as np

from sct import scenario as S

I18N = Path(__file__).parent / "i18n"
SERVICE_KEYS = ("avg_time_s", "p90_time_s")       # per service; the other KPI names are unique


# ---- texts -------------------------------------------------------------------------

@lru_cache(maxsize=8)
def _texts(lang: str) -> dict:
    f = I18N / f"{lang}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def t(lang: str, key: str, default: str | None = None, **params) -> str:
    """The text for `key` in `lang`, else English, else `default` (else the key)."""
    for src in (_texts(lang), _texts("en")):
        v = src
        for part in key.split("."):
            v = v.get(part) if isinstance(v, dict) else None
        if isinstance(v, str):
            for k, val in params.items():
                v = v.replace("{{" + k + "}}", str(val))
            return v
    return default if default is not None else key


def kpi_label(lang: str, key: str) -> str:
    if key.startswith("reached_"):
        return t(lang, "kpi.reached", min=key.split("_", 1)[1])
    if key.startswith("buildings_"):
        return t(lang, "kpi.buildings", min=key.split("_", 1)[1])
    return t(lang, f"kpi.{key}", default=key)


# ---- link (rules 3-4) ----------------------------------------------------------------

def make_link(base_url: str, scenario: dict, data_version: str, view: dict) -> str:
    """Rule 3: the scenario, the data version and the map view, in the URL."""
    payload = {"v": 1, "scenario": S.parse(scenario).to_json(), "data_version": data_version, "view": view}
    raw = zlib.compress(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"), 9)
    token = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    return f"{base_url.rstrip('/')}/?link={token}"


def read_link(url_or_token: str) -> dict:
    """Rule 4: what the link holds; the scenario is checked again."""
    token = url_or_token.split("link=", 1)[-1].split("&", 1)[0]
    try:
        payload = json.loads(zlib.decompress(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))))
    except (ValueError, zlib.error):
        raise S.ScenarioError("invalid_link")
    if not isinstance(payload, dict) or payload.get("v") != 1:
        raise S.ScenarioError("invalid_link")
    payload["scenario"] = S.parse(payload.get("scenario")).to_json()
    return payload


# ---- CSV (rules 5-7) -------------------------------------------------------------------

def kpi_order(keys) -> list[str]:
    """The kpis/logic order, whatever order the keys come in (jsonb reorders them):
    reached_* then buildings_* by minutes, then avg_time_s, p90_time_s, then the rest."""
    def rank(k: str):
        for i, pre in enumerate(("reached_", "buildings_")):
            if k.startswith(pre):
                try:
                    return (i, float(k[len(pre):]), k)
                except ValueError:
                    return (i, float("inf"), k)
        return ({"avg_time_s": 2, "p90_time_s": 3}.get(k, 4), 0.0, k)
    return sorted(keys, key=rank)


def _district_order(districts: dict) -> list:
    def key(d):
        try:
            return (0, int(d), str(d))
        except (TypeError, ValueError):
            return (1, 0, str(d))
    return sorted(districts, key=key)


def columns(area: dict) -> list[tuple[str, tuple[str, ...]]]:
    """(column id, path into an area's KPIs), in a fixed order."""
    out = []
    for svc in ("ambulance", "fire"):
        for key in kpi_order(area.get(svc, {})):
            cid = f"{svc}_{key}" if key in SERVICE_KEYS else key
            out.append((cid, (svc, key)))
    for key in ("white_spot_people", "people_present", "residents"):
        if key in area:
            out.append((key, (key,)))
    return out


def _at(d, path):
    for k in path:
        d = d.get(k) if isinstance(d, dict) else None
    return d


def _name(names: dict, d) -> str:
    """District name by id, whether the id came as a number or (from JSON) as text."""
    for k in (d, str(d)):
        if k in names:
            return names[k]
    try:
        return names.get(int(d), str(d))
    except (TypeError, ValueError):
        return str(d)


def csv_bytes(kpis: dict, lang: str, district_names: dict | None = None, compare: bool = False) -> bytes:
    """Rule 5: one row for the city and one per district, one column per KPI.
    Rule 6: a comparison (compare.kpi_table) has A, B and diff per KPI.
    Rule 7: UTF-8 with BOM, headers in the UI language."""
    names = district_names or {}
    city = kpis["city"]
    cols = columns(city)
    head = [t(lang, "csv.district")]
    for cid, _ in cols:
        label = t(lang, f"csv.col.{cid}", default=cid)
        if compare:
            head += [f"{label}_{t(lang, 'csv.a')}", f"{label}_{t(lang, 'csv.b')}", f"{label}_{t(lang, 'csv.diff')}"]
        else:
            head.append(label)
    dist = kpis.get("districts", {})
    rows = [(t(lang, "csv.city"), city)] + [(_name(names, d), dist[d]) for d in _district_order(dist)]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(head)
    for name, area in rows:
        line = [name]
        for _, path in cols:
            v = _at(area, path)
            if compare:
                v = v or {}
                line += [_cell(v.get("a")), _cell(v.get("b")), _cell(v.get("diff"))]
            else:
                line.append(_cell(v))
        w.writerow(line)
    return "﻿".encode("utf-8") + buf.getvalue().encode("utf-8")


def _cell(v):
    return "" if v is None else v


# ---- GeoPackage (rules 8-9) ---------------------------------------------------------------

_WKT_4326 = ('GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],'
             'PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433],AUTHORITY["EPSG","4326"]]')


def _gpkg_geom(g) -> bytes:
    """GeoPackage binary: header (little endian, xy envelope, srs 4326) + WKB."""
    import shapely
    x1, y1, x2, y2 = g.bounds
    return (b"GP" + bytes([0, 0b00000011]) + struct.pack("<i", 4326) + struct.pack("<4d", x1, x2, y1, y2)
            + shapely.to_wkb(g, byte_order=1, output_dimension=2))


def write_gpkg(path: Path, layers: list[dict]) -> None:
    """layers: {name, geometry (POINT|LINESTRING|MULTIPOLYGON…), fields [(name, INTEGER|REAL|TEXT)],
    rows [(shapely geometry in EPSG:4326, values…)]}."""
    path = Path(path)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    con.execute("PRAGMA application_id = 1196444487")          # 'GPKG'
    con.execute("PRAGMA user_version = 10300")
    con.executescript("""
        CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL, srs_id INTEGER PRIMARY KEY,
            organization TEXT NOT NULL, organization_coordsys_id INTEGER NOT NULL, definition TEXT NOT NULL,
            description TEXT);
        CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT NOT NULL,
            identifier TEXT UNIQUE, description TEXT DEFAULT '',
            last_change DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            min_x DOUBLE, min_y DOUBLE, max_x DOUBLE, max_y DOUBLE, srs_id INTEGER,
            CONSTRAINT fk_gc_r_srs_id FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys(srs_id));
        CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL, column_name TEXT NOT NULL,
            geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL, z TINYINT NOT NULL, m TINYINT NOT NULL,
            CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name),
            CONSTRAINT fk_gc_tn FOREIGN KEY (table_name) REFERENCES gpkg_contents(table_name),
            CONSTRAINT fk_gc_srs FOREIGN KEY (srs_id) REFERENCES gpkg_spatial_ref_sys (srs_id));
    """)
    con.executemany("INSERT INTO gpkg_spatial_ref_sys VALUES (?, ?, ?, ?, ?, ?)", [
        ("Undefined cartesian SRS", -1, "NONE", -1, "undefined", None),
        ("Undefined geographic SRS", 0, "NONE", 0, "undefined", None),
        ("WGS 84 geodetic", 4326, "EPSG", 4326, _WKT_4326, "longitude/latitude coordinates in decimal degrees"),
    ])
    for layer in layers:
        name, fields, rows = layer["name"], layer["fields"], layer["rows"]
        cols = ", ".join(f'"{f}" {typ}' for f, typ in fields)
        con.execute(f'CREATE TABLE "{name}" (fid INTEGER PRIMARY KEY AUTOINCREMENT, geom {layer["geometry"]}'
                    + (f", {cols}" if cols else "") + ")")
        b = [r[0].bounds for r in rows if r[0] is not None and not r[0].is_empty]
        ext = (min(q[0] for q in b), min(q[1] for q in b), max(q[2] for q in b), max(q[3] for q in b)) if b else (None,) * 4
        con.execute("INSERT INTO gpkg_contents (table_name, data_type, identifier, min_x, min_y, max_x, max_y, srs_id) "
                    "VALUES (?, 'features', ?, ?, ?, ?, ?, 4326)", (name, name, *ext))
        con.execute("INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', ?, 4326, 0, 0)", (name, layer["geometry"]))
        marks = ", ".join("?" * (len(fields) + 1))
        names = ", ".join(["geom"] + [f'"{f}"' for f, _ in fields])
        con.executemany(f'INSERT INTO "{name}" ({names}) VALUES ({marks})',
                        [(None if r[0] is None else _gpkg_geom(r[0]), *[_sql(v) for v in r[1:]]) for r in rows])
    con.commit()
    con.close()


def _sql(v):
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return None if not np.isfinite(v) else float(v)
    if isinstance(v, float) and not np.isfinite(v):
        return None
    return v


def _time(v: float, cutoff: float) -> int | None:
    return int(np.floor(v + 0.5)) if np.isfinite(v) and v <= cutoff else None


def flat_kpis(area: dict) -> dict:
    """An area's KPIs as GeoPackage fields: `<service>_<kpi>` and the totals."""
    out = {}
    for svc in ("ambulance", "fire"):
        for k in kpi_order(area.get(svc, {})):
            out[f"{svc}_{k}"] = area[svc][k]
    for k in ("white_spot_people", "people_present", "residents"):
        if k in area:
            out[k] = area[k]
    return out


def run_layers(conn, state, r, s, kpis: dict, recommendation: dict | None = None) -> list[dict]:
    """Rule 8: streets, buildings, districts, stations and, for a recommendation,
    ideal points and real spots. Field names as in the API (rule 9)."""
    import shapely
    from pyproj import Transformer
    from shapely import from_wkb
    from shapely.geometry import Point
    from sct import compute
    from sct.logic import routing as R
    tf = Transformer.from_crs("EPSG:32634", "EPSG:4326", always_xy=True)
    g = r.graph if r.graph is not None else state.graph
    cutoff = r.params["cutoff"]
    st = {svc: R.street_times(g, r.routing[svc], r.seg_time) for svc in compute.SERVICES}
    if g.geoms is not None:
        lines = [shapely.transform(line, lambda xy: np.column_stack(tf.transform(xy[:, 0], xy[:, 1]))) for line in g.geoms]
    else:
        from shapely.geometry import LineString
        lines = [LineString([(g.node_lon[a], g.node_lat[a]), (g.node_lon[b], g.node_lat[b])])
                 for a, b in zip(g.seg_from, g.seg_to)]
    streets = {"name": "streets", "geometry": "LINESTRING",
               "fields": [("id", "INTEGER"), ("road_type", "TEXT"), ("ambulance_time_s", "INTEGER"),
                          ("fire_time_s", "INTEGER")],
               "rows": [(lines[k], int(g.seg_ids[k]), str(g.road_type[k]), _time(st["ambulance"][k], cutoff),
                         _time(st["fire"][k], cutoff)) for k in range(g.n_segments)]}
    q = compute.points(conn, state, r, s)
    amb, fire = q["building_time"]("ambulance"), q["building_time"]("fire")
    buildings = {"name": "buildings", "geometry": "POINT",
                 "fields": [("id", "TEXT"), ("building_type", "TEXT"), ("ambulance_time_s", "INTEGER"),
                            ("fire_time_s", "INTEGER")],
                 "rows": [(Point(lo, la), q["building_id"][k], q["building_type"][k],
                           _time(amb[k], cutoff), _time(fire[k], cutoff))
                          for k, (lo, la) in enumerate(zip(q["building_lon"], q["building_lat"]))]}
    drows = conn.execute("SELECT id, name_bg, name_en, ST_AsBinary(geom) FROM version_district "
                         "WHERE data_version = %s ORDER BY id", (state.data_version,)).fetchall()
    dk = {str(k): flat_kpis(v) for k, v in kpis.get("districts", {}).items()}
    kfields = sorted({f for v in dk.values() for f in v}) or sorted(flat_kpis(kpis["city"]))
    districts = {"name": "districts", "geometry": "MULTIPOLYGON",
                 "fields": [("id", "INTEGER"), ("name_bg", "TEXT"), ("name_en", "TEXT")]
                 + [(f, "INTEGER" if f.endswith("_time_s") or f in ("white_spot_people", "people_present", "residents")
                     else "REAL") for f in kfields],
                 "rows": [(from_wkb(bytes(w)), i, bg, en, *[dk.get(str(i), {}).get(f) for f in kfields])
                          for i, bg, en, w in drows]}
    stations = {"name": "stations", "geometry": "POINT",
                "fields": [("id", "TEXT"), ("service", "TEXT"), ("crews_total", "INTEGER"), ("crews_free", "INTEGER")],
                "rows": [(Point(x.lon, x.lat), x.id, x.service, x.crews_total, x.crews_free) for x in r.stations]}
    layers = [streets, buildings, districts, stations]
    if recommendation:
        ideal = {"name": "ideal_points", "geometry": "POINT",
                 "fields": [("ideal_point", "INTEGER"), ("service", "TEXT"), ("gain", "REAL"), ("moves", "TEXT")],
                 "rows": [(Point(*x["location"]), x["ideal_point"], recommendation["service"], x.get("gain"), x.get("moves"))
                          for x in recommendation["stations"]]}
        spots = {"name": "real_spots", "geometry": "POINT",
                 "fields": [("id", "TEXT"), ("kind", "TEXT"), ("ideal_point", "INTEGER"), ("distance_m", "INTEGER"),
                            ("gain", "REAL"), ("rank", "INTEGER")],
                 "rows": [(Point(*sp["location"]), sp["id"], sp["kind"], x["ideal_point"], sp["distance_m"], sp["gain"],
                           n + 1) for x in recommendation["stations"] for n, sp in enumerate(x.get("spots", []))]}
        layers += [ideal, spots]
    return layers


def gpkg_bytes(layers: list[dict]) -> bytes:
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "export.gpkg"
        write_gpkg(f, layers)
        return f.read_bytes()


# ---- PDF report (rules 1-2) ------------------------------------------------------------------

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")


def _fonts() -> tuple[str, str]:
    """DejaVu Sans has the Cyrillic glyphs (rule 2: Bulgarian reports)."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "DejaVuSans" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVuSans", str(FONT_DIR / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
    return "DejaVuSans", "DejaVuSans-Bold"


def scenario_words(sc: dict, lang: str) -> list[str]:
    """Rule 1.2: the scenario in plain words; every field that differs from its default.
    The time is always given: its default ("now") is a different moment for every reader."""
    s = S.parse(sc)
    out = [t(lang, "field.time", value=s.local_time.strftime("%Y-%m-%d %H:%M"))]
    if s.holiday:
        out.append(t(lang, "field.holiday"))
    if s.weather != "live":
        out.append(t(lang, "field.weather", value=t(lang, f"weather.{s.weather}")))
    for f in ("works", "stations", "additions", "incidents"):
        if getattr(s, f):
            out.append(t(lang, f"field.{f}", count=len(getattr(s, f))))
    if s.parameters:
        out.append(t(lang, "field.parameters", names=", ".join(sorted(s.parameters))))
    return out


def pdf_bytes(kind: str, content: dict, lang: str = "en", map_png: bytes | None = None,
              district_names: dict | None = None, sources: list[dict] | None = None,
              quality: list[dict] | None = None, now: datetime | None = None) -> bytes:
    """kind: scenario | compare | recommend. content:
    - scenario: {scenario, data_version, kpis}
    - compare: {scenario_a, scenario_b, data_version, compare}   (sct.compare.compare)
    - recommend: {scenario, data_version, kpis, recommendation} (sct.recommend, with spots)"""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    regular, bold = _fonts()
    body = ParagraphStyle("body", fontName=regular, fontSize=9, leading=12)
    h1 = ParagraphStyle("h1", fontName=bold, fontSize=16, leading=20, spaceAfter=4)
    h2 = ParagraphStyle("h2", fontName=bold, fontSize=11, leading=14, spaceBefore=8, spaceAfter=4)
    names = district_names or {}
    now = now or datetime.now(S.SOFIA)
    flow = []
    P = lambda text, st=body: Paragraph(_esc(text), st)

    def table(rows, widths=None):
        tb = Table(rows, colWidths=widths, repeatRows=1)
        tb.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), regular, 7.5), ("FONT", (0, 0), (-1, 0), bold, 7.5),
                                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
                                ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return tb

    # 1.1 title and date
    flow.append(P(t(lang, f"report.title_{kind}"), h1))
    flow.append(P(t(lang, "report.generated", time=now.strftime("%Y-%m-%d %H:%M"))))
    if content.get("data_version"):
        flow.append(P(t(lang, "report.data_version", version=content["data_version"])))
    # 1.2 the scenario(s)
    if kind == "compare":
        for key, title in (("scenario_a", "report.scenario_a"), ("scenario_b", "report.scenario_b")):
            flow.append(P(t(lang, title), h2))
            flow += [P(x) for x in scenario_words(content[key], lang)]
    else:
        flow.append(P(t(lang, "report.scenario"), h2))
        flow += [P(x) for x in scenario_words(content["scenario"], lang)]
    # 1.3 the map
    flow.append(P(t(lang, "report.map"), h2))
    if map_png:
        img = Image(io.BytesIO(map_png))
        ratio = img.imageHeight / img.imageWidth if img.imageWidth else 0.625
        img.drawWidth, img.drawHeight = 170 * mm, 170 * mm * ratio
        flow.append(img)
    else:
        flow.append(P(t(lang, "report.no_map")))
    # 1.4-1.6 KPIs
    cmp = kind == "compare"
    k = content["compare"]["kpis"] if cmp else content["kpis"]
    head = content["compare"]["headline"] if cmp else k["headline"]
    city = k["city"]

    def kpi_cells(v):
        if cmp:
            v = v or {}
            word = t(lang, f"report.{v['better']}") if v.get("better") else ""
            return [_fmt(v.get("a")), _fmt(v.get("b")), f"{_fmt(v.get('diff'))} {word}".strip()]
        return [_fmt(v)]

    vhead = [t(lang, "report.a"), t(lang, "report.b"), t(lang, "report.diff")] if cmp else [t(lang, "report.value")]
    flow.append(P(t(lang, "report.headline"), h2))
    flow.append(table([[t(lang, "report.kpi")] + vhead]
                      + [[f"{t(lang, f'service.{svc}')}: {kpi_label(lang, head[svc])}"] + kpi_cells(city[svc][head[svc]])
                         for svc in ("ambulance", "fire")]))
    flow.append(P(t(lang, "report.all_kpis"), h2))
    rows = [[t(lang, "report.kpi")] + vhead]
    for cid, path in columns(city):
        svc = path[0] if len(path) == 2 else None
        label = (f"{t(lang, f'service.{svc}')}: " if svc else "") + kpi_label(lang, path[-1])
        rows.append([label] + kpi_cells(_at(city, path)))
    flow.append(table(rows))
    flow.append(P(t(lang, "report.districts"), h2))
    cols = [c for c in columns(city) if c[1][-1] not in ("people_present", "residents")]
    drows = [[t(lang, "csv.district")] + [kpi_label(lang, p[-1]) + (f" ({t(lang, f'service.{p[0]}')})" if len(p) == 2 and
                                                                       p[-1] in SERVICE_KEYS else "") for _, p in cols]]
    for d, area in k.get("districts", {}).items():
        line = [_name(names, d)]
        for _, path in cols:
            v = _at(area, path)
            if cmp:
                v = v or {}
                line.append(f"{_fmt(v.get('a'))} / {_fmt(v.get('b'))} / {_fmt(v.get('diff'))}")
            else:
                line.append(_fmt(v))
        drows.append(line)
    if cmp:
        flow.append(P(f"{t(lang, 'report.a')} / {t(lang, 'report.b')} / {t(lang, 'report.diff')}"))
    flow.append(table([[Paragraph(_esc(str(c)), ParagraphStyle("c", fontName=regular, fontSize=6.5, leading=8))
                        for c in row] for row in drows]))
    # 1.7 recommendation
    if kind == "recommend":
        rec = content["recommendation"]
        flow.append(P(t(lang, "report.recommendation"), h2))
        for n, st in enumerate(rec["stations"], 1):
            line = t(lang, "report.station", n=n) + f" ({st['location'][1]:.5f}, {st['location'][0]:.5f}), " \
                + t(lang, "report.gain", gain=_fmt(st.get("gain")))
            if st.get("moves"):
                line += ", " + t(lang, "report.moves", id=st["moves"])
            flow.append(P(line))
            if st.get("spots"):
                for sp in st["spots"]:
                    flow.append(P("• " + t(lang, "report.spot", kind=t(lang, f"spot_kind.{sp['kind']}", default=sp["kind"]),
                                           distance=sp["distance_m"], gain=_fmt(sp["gain"]))))
            elif "spots" in st:
                flow.append(P("• " + t(lang, "report.no_spot")))
    # 1.8 data sources and their fetch times, with the quality checks (core/data/quality rule 5)
    flow.append(P(t(lang, "report.sources"), h2))
    flow.append(table([[t(lang, "report.source"), t(lang, "report.fetched_at")]]
                      + [[x["source"], x.get("fetched_at") or t(lang, "report.never")] for x in (sources or [])]))
    if quality:
        flow.append(P(t(lang, "report.quality"), h2))
        flow.append(table([[t(lang, "report.source"), t(lang, "report.check"), t(lang, "report.result")]]
                          + [[x["source"], x["check"], x["result"]] for x in quality]))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                      bottomMargin=16 * mm, title=t(lang, f"report.title_{kind}")).build(flow)
    return buf.getvalue()


def _fmt(v) -> str:
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:.1f}"
    return str(v)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
