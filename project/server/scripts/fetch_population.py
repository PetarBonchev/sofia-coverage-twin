"""Fetch GHS-POP and ENACT-POP once and keep the Sofia cells as CSV (data-sync/data: "once").

Run in the server image:  pip install rasterio && python scripts/fetch_population.py /data/population-src
Writes data/population/ghs_pop_2020_100m.csv and enact_pop_2011_1km.csv.
"""
from __future__ import annotations

import csv
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import from_bounds
from pyproj import Transformer

JRC = "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata"
GHS = f"{JRC}/GHSL/GHS_POP_GLOBE_R2023A/GHS_POP_E2020_GLOBE_R2023A_54009_100/V1-0/tiles/GHS_POP_E2020_GLOBE_R2023A_54009_100_V1_0_R4_C20.zip"
ENACT = f"{JRC}/ENACT/ENACT_POP_2011_EU28_R2020A/ENACT_POP_{{dn}}{{m:02d}}2011_EU28_R2020A_3035_1K/V1-0/ENACT_POP_{{dn}}{{m:02d}}2011_EU28_R2020A_3035_1K_V1_0.zip"
# Sofia Municipality with a margin (lon/lat)
BBOX = (22.95, 42.45, 23.75, 42.92)
OUT = Path(__file__).resolve().parents[1] / "data" / "population"


def get(url: str, cache: Path) -> Path:
    f = cache / url.rsplit("/", 1)[1]
    if not f.exists():
        print("download", url, flush=True)
        urllib.request.urlretrieve(url, f)
    return f


def tif_in(zip_path: Path) -> str:
    with zipfile.ZipFile(zip_path) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".tif"))
    return f"zip://{zip_path}!{name}"


def window_cells(path: str, crs: str):
    t = Transformer.from_crs(4326, crs, always_xy=True)
    xs, ys = t.transform([BBOX[0], BBOX[2], BBOX[0], BBOX[2]], [BBOX[1], BBOX[1], BBOX[3], BBOX[3]])
    with rasterio.open(path) as r:
        w = from_bounds(min(xs), min(ys), max(xs), max(ys), r.transform).round_offsets().round_lengths()
        a = r.read(1, window=w).astype("float64")
        nodata = r.nodata
        tr = r.window_transform(w)
    if nodata is not None:
        a[a == nodata] = 0
    a[~np.isfinite(a) | (a < 0)] = 0
    rows, cols = np.indices(a.shape)
    cx, cy = tr * (cols + 0.5, rows + 0.5)
    return a, cx, cy


def main(cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    a, cx, cy = window_cells(tif_in(get(GHS, cache)), "ESRI:54009")
    m = a > 0
    with open(OUT / "ghs_pop_2020_100m.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x_54009", "y_54009", "residents"])
        for x, y, v in zip(cx[m], cy[m], a[m]):
            w.writerow([int(round(x)), int(round(y)), round(float(v), 3)])
    print("ghs cells", int(m.sum()), "sum", round(float(a[m].sum())))

    grids = {}
    for dn in ("D", "N"):
        for month in range(1, 13):
            arr, ex, ey = window_cells(tif_in(get(ENACT.format(dn=dn, m=month), cache)), "EPSG:3035")
            grids[(dn, month)] = arr
    keep = sum(g for g in grids.values()) > 0
    with open(OUT / "enact_pop_2011_1km.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["x_3035", "y_3035"] + [f"{dn.lower()}{m:02d}" for dn in ("D", "N") for m in range(1, 13)])
        for i, j in zip(*np.nonzero(keep)):
            w.writerow([int(round(ex[i, j])), int(round(ey[i, j]))]
                       + [round(float(grids[(dn, m)][i, j]), 2) for dn in ("D", "N") for m in range(1, 13)])
    print("enact cells", int(keep.sum()))


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "/data/population-src"))
