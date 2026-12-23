"""OSM: download the Geofabrik extract and cut it to Sofia Municipality.

data-sync/data: weekly; every OSM sync creates a new data version (rule 2);
a failed sync keeps the last good data (rule 6); the fetch is recorded with
its source and time (rule 7).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

import psycopg

from sct.db.versions import create_version, record_fetch

GEOFABRIK_URL = "https://download.geofabrik.de/europe/bulgaria/bulgaria-latest.osm.pbf"
SOFIA_MUNICIPALITY_RELATION = 7276261   # "Столична община", admin_level 5
SOURCE = "osm"


class SyncError(Exception):
    pass


@dataclass
class Extract:
    data_version: str
    path: Path
    fetch_id: int


def _run(*args: str) -> str:
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0:
        raise SyncError(f"{args[0]} {args[1]}: {p.stderr.strip()[:500]}")
    return p.stdout


def download(url: str, dest: Path) -> str:
    """Download `url` to `dest` and check it against Geofabrik's .md5 file. Returns the md5."""
    md5 = hashlib.md5()
    with urllib.request.urlopen(url, timeout=60) as r, open(dest, "wb") as f:
        while chunk := r.read(1 << 20):
            md5.update(chunk)
            f.write(chunk)
    digest = md5.hexdigest()
    with urllib.request.urlopen(url + ".md5", timeout=60) as r:
        expected = r.read().decode().split()[0]
    if digest != expected:
        raise SyncError(f"md5 mismatch: got {digest}, expected {expected}")
    return digest


def boundary_file(src: Path, relation_id: int, dest: Path) -> Path:
    _run("osmium", "getid", "-O", "-r", str(src), f"r{relation_id}", "-o", str(dest))
    return dest


def boundary_geojson(boundary: Path) -> dict:
    """The boundary relation as a GeoJSON MultiPolygon."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "b.geojson"
        _run("osmium", "export", "-O", str(boundary), "--geometry-types=polygon", "-o", str(out), "-f", "geojson")
        features = [f for f in json.loads(out.read_text())["features"] if f["properties"].get("boundary") == "administrative"]
    if len(features) != 1:
        raise SyncError(f"expected one boundary polygon, found {len(features)}")
    g = features[0]["geometry"]
    if g["type"] == "Polygon":
        g = {"type": "MultiPolygon", "coordinates": [g["coordinates"]]}
    return g


def cut(src: Path, boundary: Path, dest: Path) -> None:
    _run("osmium", "extract", "-O", "-s", "complete_ways", "--set-bounds", "-p", str(boundary), str(src), "-o", str(dest))


def osm_timestamp(path: Path) -> datetime | None:
    """Replication time from the header; a cut file has none, so then the
    newest object time in the data."""
    out = _run("osmium", "fileinfo", "-g", "header.option.osmosis_replication_timestamp", str(path)).strip()
    if not out:
        out = _run("osmium", "fileinfo", "-e", "-g", "data.timestamp.last", str(path)).strip()
    if not out:
        return None
    return datetime.fromisoformat(out.replace("Z", "+00:00"))


def sync(conn: psycopg.Connection, data_dir: Path, on: date, source: str | Path = GEOFABRIK_URL,
         boundary: Path | None = None, now: datetime | None = None, ready: bool = True) -> Extract:
    """One OSM sync. `source` is the Geofabrik URL or, for tests, a local .osm.pbf.
    `boundary` is an .osm file with the municipality relation; by default it is
    taken from the download itself."""
    now = now or datetime.now(timezone.utc)
    data_dir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=data_dir, prefix="sync-"))
    try:
        if isinstance(source, Path):
            raw, ref = source, str(source)
        else:
            raw = work / "download.osm.pbf"
            ref = f"{source} md5={download(source, raw)}"
        b = boundary or boundary_file(raw, SOFIA_MUNICIPALITY_RELATION, work / "boundary.osm")
        geom = boundary_geojson(b)
        version_dir = data_dir / on.isoformat()
        version_dir.mkdir(exist_ok=True)
        out = version_dir / "sofia.osm.pbf"
        cut(raw, b, out)
        stamp = osm_timestamp(out)
    except (SyncError, OSError) as e:
        conn.rollback()
        record_fetch(conn, SOURCE, now, ref=str(source), status="failed", error=str(e)[:1000])
        conn.commit()
        raise SyncError(str(e)) from e
    finally:
        shutil.rmtree(work, ignore_errors=True)

    fetch_id = record_fetch(conn, SOURCE, now, ref=ref)
    version = create_version(conn, fetch_id, on, ready)
    conn.execute(
        "INSERT INTO data.osm_extract (data_version, fetch_id, path, bytes, osm_timestamp, boundary) "
        "VALUES (%s, %s, %s, %s, %s, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326))",
        (version, fetch_id, str(out), out.stat().st_size, stamp, json.dumps(geom)),
    )
    conn.commit()
    return Extract(version, out, fetch_id)


def remove_files(data_dir: Path, versions: list[str]) -> None:
    """Delete the files of pruned versions (data-sync/data rule 3)."""
    for v in versions:
        shutil.rmtree(data_dir / v, ignore_errors=True)
