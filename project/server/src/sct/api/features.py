"""OGC API Features collections served by pygeoapi (core/api/conventions rule 1).

One provider for every collection. It reads PostGIS at request time
(DATABASE_URL), so the same code serves the app and the tests. Rows belong
to a data version: `?data_version=` picks one, the default is the newest
(rule 4). Field names follow the API conventions (units in the name).
"""
from __future__ import annotations

import json

import psycopg
from pygeoapi.provider.base import BaseProvider, ProviderItemNotFoundError

from sct.db.versions import newest_version
from sct.settings import database_url

# collection → source (table or view with `data_version`), id column, fields (name → SQL, type)
COLLECTIONS: dict[str, dict] = {
    "streets": {"source": "data.road_segment", "id": "id", "fields": {
        "road_type": ("road_type", "string"), "length_m": ("length_m", "number"),
        "speed_limit_kmh": ("speed_limit_kmh", "number"), "contraflow": ("contraflow", "boolean"),
        "from_node": ("from_node", "integer"), "to_node": ("to_node", "integer")}},
    "buildings": {"source": "data.building", "id": "id", "fields": {
        "building_type": ("building_type", "string"), "levels": ("levels", "number"),
        "footprint_m2": ("footprint_m2", "number"), "district": ("district", "integer")}},
    "stations": {"source": "data.station", "id": "id", "fields": {
        "service": ("service", "string"), "name": ("name", "string"), "address": ("address", "string"),
        "crews_list": ("crews_total", "integer"),
        # Settings override the list (core/data/stations rule 3); with no scenario every crew is free
        "crews_total": ("coalesce((SELECT c.crews_total FROM station_crews c WHERE c.station_id = t.id), crews_total)",
                        "integer"),
        "crews_free": ("coalesce((SELECT c.crews_total FROM station_crews c WHERE c.station_id = t.id), crews_total)",
                       "integer")}},
    "population": {"source": "version_population_point", "id": "id", "fields": {
        "district": ("district", "integer"), "residents": ("residents", "number"),
        "day_ratio": ("day_ratio", "array")}},
    "districts": {"source": "version_district", "id": "id", "fields": {
        "name_bg": ("name_bg", "string"), "name_en": ("name_en", "string"),
        "residents_2021": ("residents_2021", "integer")}},
    "ideal_points": {"source": "data.ideal_point", "id": "id", "fields": {}},
    "real_spots": {"source": "data.real_spot", "id": "id", "fields": {
        "kind": ("kind", "string"), "area_m2": ("area_m2", "number")}},
    "presets": {"source": "data.preset", "id": "type", "geom": "source_centre", "fields": {
        "type": ("type", "string"), "residents": ("residents", "number"), "buildings": ("buildings", "integer"),
        "area_m2": ("area_m2", "number"), "approximate": ("approximate", "boolean")}},
}


def _json_value(v):
    if isinstance(v, float) and v != v:
        return None
    return v


class SctFeatures(BaseProvider):
    """provider data: the collection key in COLLECTIONS."""

    def __init__(self, provider_def):
        super().__init__(provider_def)
        self.c = COLLECTIONS[self.data]
        self.id_field = "id"
        self.get_fields()

    def get_fields(self, **kwargs):
        if not self._fields:
            self._fields = {"data_version": {"type": "string"},
                            **{k: {"type": t} for k, (_, t) in self.c["fields"].items()}}
        return self._fields

    def _source(self, conn, version):
        if self.data != "stations":
            return self.c["source"]
        from sct.station_settings import shift_crews
        shift = shift_crews(conn, version)
        if not shift:
            return self.c["source"]
        # Calculate the entire shift before filtering or paginating stations.
        allocation = psycopg.sql.Literal(json.dumps(shift)).as_string(conn)
        return ("(SELECT id, service, name, address, geom, data_version, "
                f"coalesce(({allocation}::jsonb ->> id)::integer, crews_total) AS crews_total FROM data.station)")

    def _select(self, skip_geometry: bool = False, select_properties=None) -> str:
        cols = [f"{self.c['id']}::text AS __id", "data_version"]
        for name, (sql, _) in self.c["fields"].items():
            if not select_properties or name in select_properties:
                cols.append(f"{sql} AS \"{name}\"")
        if not skip_geometry:
            cols.append(f"ST_AsGeoJSON({self.c.get('geom', 'geom')}, 7) AS __geom")
        return ", ".join(cols)

    def _feature(self, row: dict) -> dict:
        geom = row.pop("__geom", None)
        fid = row.pop("__id")
        props = {k: _json_value(v) for k, v in row.items()}
        return {"type": "Feature", "id": fid, "geometry": json.loads(geom) if geom else None, "properties": props}

    def query(self, offset=0, limit=10, resulttype="results", bbox=[], datetime_=None, properties=[],
              sortby=[], select_properties=[], skip_geometry=False, q=None, filterq=None, **kwargs):
        from psycopg.rows import dict_row
        with psycopg.connect(database_url()) as conn:
            props = dict(properties or [])
            v = props.pop("data_version", None) or newest_version(conn)
            where, args = ["data_version = %s"], [v]
            for name, value in props.items():
                if name in self.c["fields"]:
                    where.append(f"{self.c['fields'][name][0]}::text = %s")
                    args.append(str(value))
            if bbox:
                where.append(f"{self.c.get('geom', 'geom')} && ST_MakeEnvelope(%s, %s, %s, %s, 4326)")
                args += [float(x) for x in bbox[:4]]
            sql_where = " AND ".join(where)
            src = f"{self._source(conn, v)} t"
            matched = conn.execute(f"SELECT count(*) FROM {src} WHERE {sql_where}", args).fetchone()[0]
            if resulttype == "hits":
                return {"type": "FeatureCollection", "features": [], "numberMatched": matched, "numberReturned": 0}
            order = f"{self.c['id']}"
            if sortby:
                order = ", ".join(f"\"{s['property']}\" {'DESC' if s.get('order') == '-' else 'ASC'}"
                                  for s in sortby if s["property"] in self.c["fields"]) or order
            with conn.cursor(row_factory=dict_row) as cur:
                rows = cur.execute(f"SELECT {self._select(skip_geometry, select_properties)} FROM {src} "
                                   f"WHERE {sql_where} ORDER BY {order} LIMIT %s OFFSET %s",
                                   args + [int(limit), int(offset)]).fetchall()
        feats = [self._feature(dict(r)) for r in rows]
        return {"type": "FeatureCollection", "features": feats, "numberMatched": matched,
                "numberReturned": len(feats)}

    def get(self, identifier, **kwargs):
        """An item of the newest data version (`<data_version>/<id>` picks another)."""
        from psycopg.rows import dict_row
        ident = str(identifier)
        with psycopg.connect(database_url()) as conn:
            v, _, i = ident.rpartition("/")
            v = v or newest_version(conn)
            with conn.cursor(row_factory=dict_row) as cur:
                row = cur.execute(f"SELECT {self._select()} FROM {self._source(conn, v)} t "
                                  f"WHERE data_version = %s AND {self.c['id']}::text = %s", (v, i)).fetchone()
        if row is None:
            raise ProviderItemNotFoundError(f"{self.data} {identifier}")
        return self._feature(dict(row))
