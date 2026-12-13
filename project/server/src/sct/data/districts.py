"""Districts: Sofiaplan borders joined to NSI census 2021 totals (core/data/districts).

Both are once-only sources (data-sync/data rule 1), read from files:
- borders: GeoJSON, one feature per district with the Bulgarian name in
  property `name_bg` (or `name`), EPSG:4326;
- census: CSV with columns `name_bg,residents_2021`.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

import psycopg
from shapely.geometry import MultiPolygon, shape

from sct.db.versions import record_fetch

COUNT = 24
DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "districts"
BORDERS = DATA_DIR / "borders.geojson"
CENSUS = DATA_DIR / "census_2021.csv"
SOURCE = "districts"

# Official Bulgarian transliteration (Закон за транслитерацията, 2009)
_TR = dict(zip("абвгдежзийклмнопрстуфхцчшщъьюя",
               ["a", "b", "v", "g", "d", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s",
                "t", "u", "f", "h", "ts", "ch", "sh", "sht", "a", "y", "yu", "ya"]))


class DistrictError(Exception):
    def __init__(self, code: str, params: dict):
        super().__init__(f"{code}: {params}")
        self.code, self.params = code, params


def transliterate(text: str) -> str:
    """Rule 3. `ия` at the end of a word is `ia`."""
    out = []
    words = text.split(" ")
    for w in words:
        lw = w.lower()
        res = ""
        i = 0
        while i < len(w):
            ch = w[i]
            if lw[i:] == "ия":
                t = "ia"
                i += 2
            else:
                t = _TR.get(lw[i], lw[i])
                i += 1
            if ch.isupper() and t:
                t = t[0].upper() + t[1:]
            res += t
        out.append(res)
    return " ".join(out)


def _norm(name: str) -> str:
    n = " ".join(name.strip().lower().split())
    for prefix in ("район ", "р-н "):
        if n.startswith(prefix):
            n = n[len(prefix):]
    return n


def read(borders: Path, census: Path) -> list[dict]:
    feats = json.loads(borders.read_text(encoding="utf-8"))["features"]
    with open(census, encoding="utf-8-sig", newline="") as f:
        counts = {_norm(r["name_bg"]): int(r["residents_2021"]) for r in csv.DictReader(f)}
    if len(feats) != COUNT:
        raise DistrictError("district_count", {"found": len(feats), "expected": COUNT})
    out, unmatched = [], []
    for f in feats:
        p = f["properties"]
        name_bg = (p.get("name_bg") or p.get("name") or "").strip()
        if name_bg.lower().startswith("район "):
            name_bg = name_bg[6:].strip()
        key = _norm(name_bg)
        if key not in counts:
            unmatched.append(name_bg)
            continue
        g = shape(f["geometry"])
        if g.geom_type == "Polygon":
            g = MultiPolygon([g])
        out.append({"name_bg": name_bg, "name_en": transliterate(name_bg),
                    "residents_2021": counts.pop(key), "geom": g})
    # rule 2: every district gets exactly one count; any mismatch stops loading
    if unmatched or counts:
        raise DistrictError("district_name_mismatch",
                            {"borders_only": sorted(unmatched), "census_only": sorted(counts)})
    # ids: fixed by Bulgarian name order, so they do not depend on file order
    for i, d in enumerate(sorted(out, key=lambda d: d["name_bg"]), start=1):
        d["id"] = i
    return sorted(out, key=lambda d: d["id"])


def load(conn: psycopg.Connection, borders: Path, census: Path, fetched_at: datetime) -> int:
    """Store the districts as a new fetch and give it to every data version that has none."""
    ds = read(borders, census)
    fetch_id = record_fetch(conn, SOURCE, fetched_at, ref=f"{borders.name} + {census.name}")
    for d in ds:
        conn.execute(
            "INSERT INTO data.district (fetch_id, id, name_bg, name_en, residents_2021, geom) "
            "VALUES (%s, %s, %s, %s, %s, ST_SetSRID(ST_GeomFromText(%s), 4326))",
            (fetch_id, d["id"], d["name_bg"], d["name_en"], d["residents_2021"], d["geom"].wkt))
    from sct.data import quality
    from sct.parameters import defaults
    checks = quality.districts(conn, fetch_id, defaults(conn))
    quality.record(conn, fetch_id, None, checks)
    if quality.failed(checks):
        conn.execute("DELETE FROM data.district WHERE fetch_id = %s", (fetch_id,))
        conn.execute("UPDATE source_fetch SET status = 'failed', error = 'quality' WHERE id = %s", (fetch_id,))
        conn.commit()
        raise quality.QualityError(checks)
    conn.execute(
        "INSERT INTO data_version_fetch (data_version, source, fetch_id) "
        "SELECT id, %s, %s FROM data_version v WHERE NOT EXISTS "
        "(SELECT 1 FROM data_version_fetch f WHERE f.data_version = v.id AND f.source = %s)",
        (SOURCE, fetch_id, SOURCE))
    conn.commit()
    return fetch_id


def ensure_loaded(conn: psycopg.Connection, fetched_at: datetime) -> bool:
    """Once-only source: load the bundled files if no districts fetch exists yet."""
    if conn.execute("SELECT 1 FROM source_fetch WHERE source = %s AND status = 'ok'", (SOURCE,)).fetchone():
        return False
    load(conn, BORDERS, CENSUS, fetched_at)
    return True


def district_of(conn: psycopg.Connection, data_version: str, lon: float, lat: float) -> int | None:
    """Rules 4-5: the district a point falls in; a border goes to the smaller id; outside → None."""
    return conn.execute(
        "SELECT min(id) FROM version_district WHERE data_version = %s "
        "AND ST_Intersects(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326))",
        (data_version, lon, lat)).fetchone()[0]
