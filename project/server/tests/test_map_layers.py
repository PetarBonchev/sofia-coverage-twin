"""core/view/map rules 1-2: parks and trees for the map, and their tiles."""
from datetime import date, datetime, timezone

from osm_xml import write_osm
from sct.data import landuse, trees
from sct.db.versions import create_version, record_fetch

T = datetime(2026, 12, 7, tzinfo=timezone.utc)


def sq(n0, x, y, s=40):
    return {n0: (x, y, {}), n0 + 1: (x + s, y, {}), n0 + 2: (x + s, y + s, {}), n0 + 3: (x, y + s, {})}


def ring(n0):
    return [n0, n0 + 1, n0 + 2, n0 + 3, n0]


def osm(tmp_path):
    nodes = {**sq(1, 0, 0), **sq(10, 100, 0), **sq(20, 200, 0),
             90: (50, 50, {"natural": "tree"}), 91: (60, 50, {"natural": "tree"}), 92: (70, 50, {"amenity": "bench"})}
    ways = [(1, ring(1), {"leisure": "park"}), (2, ring(10), {"landuse": "residential"}), (3, ring(20), {"landuse": "retail"})]
    return write_osm(tmp_path / "m.osm", nodes, ways)


def test_rule1_parks_and_grass_are_read_with_residential_areas(tmp_path):
    got = sorted((oid, kind) for oid, kind, _ in landuse.read(osm(tmp_path)))
    assert got == [("w1", "green"), ("w2", "residential")]
    assert landuse.kind_of({"natural": "wood"}) == "green" and landuse.kind_of({"landuse": "retail"}) is None


def test_rule2_trees_are_the_tree_points(tmp_path):
    assert sorted(t[0] for t in trees.read(osm(tmp_path))) == ["n90", "n91"]


def tile_of(db, lon, lat, z=16):
    return db.execute("SELECT floor((%s + 180) / 360 * 2 ^ %s)::int, "
                      "floor((1 - ln(tan(radians(%s)) + 1 / cos(radians(%s))) / pi()) / 2 * 2 ^ %s)::int",
                      (lon, z, lat, lat, z)).fetchone()


def test_tiles_for_parks_and_trees(tmp_path, db):
    path = osm(tmp_path)
    f = record_fetch(db, "osm", T)
    v = create_version(db, f, date(2026, 12, 7))
    landuse.store(db, v, f, landuse.read(path))
    tr = trees.read(path)
    trees.store(db, v, f, tr)
    db.commit()
    x, y = tile_of(db, tr[0][1], tr[0][2])
    t = bytes(db.execute("SELECT public.trees(16, %s, %s, '{}'::json)", (x, y)).fetchone()[0])
    assert b"trees" in t and b"trunk" in t and b"crown" in t and b"top_m" in t
    assert not db.execute("SELECT public.trees(13, %s, %s, '{}'::json)", (x >> 3, y >> 3)).fetchone()[0]  # 3D zooms only
    p = bytes(db.execute("SELECT public.parks(16, %s, %s, '{}'::json)", (x, y)).fetchone()[0])
    assert b"parks" in p
    assert db.execute("SELECT count(*) FROM data.landuse WHERE kind = 'green' AND data_version = %s", (v,)).fetchone()[0] == 1
