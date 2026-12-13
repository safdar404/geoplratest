"""
Web assets for the web-map projects (16-19), built from the shared dataset:

  web/ortho_3857.jpg + web/ortho_3857.json   orthophoto warped to Web Mercator, with its lon/lat bounds
                                             (Leaflet, MapLibre and ArcGIS JS draw in EPSG:3857)
  web/ortho_32643.jpg + web/ortho_32643.json the same image in native UTM 43N (for OpenLayers + proj4)
  web/parcels.geojson                        delivered parcels in WGS 84 with crop and NDVI attributes

    python data/make_web_assets.py
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from PIL import Image
from rasterio.features import rasterize
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds

DATA = Path(__file__).resolve().parent / "mauza_421"
WEB = DATA / "web"


def warp_rgb(src_path: Path, dst_crs: str, max_px: int = 1400):
    with rasterio.open(src_path) as src:
        scale = max(src.width, src.height) / max_px
        tr, w, h = calculate_default_transform(src.crs, dst_crs, src.width, src.height, *src.bounds,
                                               resolution=None, dst_width=int(src.width / scale), dst_height=int(src.height / scale))
        out = np.zeros((src.count, h, w), dtype=src.dtypes[0])
        for b in range(src.count):
            reproject(rasterio.band(src, b + 1), out[b], src_transform=src.transform, src_crs=src.crs,
                      dst_transform=tr, dst_crs=dst_crs, resampling=Resampling.bilinear)
        west, south, east, north = rasterio.transform.array_bounds(h, w, tr)
        return out, (west, south, east, north), tr


def main() -> None:
    WEB.mkdir(exist_ok=True)
    # Web Mercator orthophoto + lon/lat bounds for L.imageOverlay / MapLibre image source
    rgb, (w, s, e, n), _ = warp_rgb(DATA / "ortho_rgb_0p5m.tif", "EPSG:3857")
    Image.fromarray(np.moveaxis(rgb, 0, -1)).save(WEB / "ortho_3857.jpg", quality=82)
    lon_lat = transform_bounds("EPSG:3857", "EPSG:4326", w, s, e, n)
    (WEB / "ortho_3857.json").write_text(json.dumps({"west": lon_lat[0], "south": lon_lat[1], "east": lon_lat[2], "north": lon_lat[3]}))
    # Native UTM image for OpenLayers ImageStatic
    with rasterio.open(DATA / "ortho_rgb_0p5m.tif") as src:
        img = src.read(out_shape=(3, src.height // 1, src.width // 1))
        Image.fromarray(np.moveaxis(img, 0, -1)).resize((src.width, src.height)).save(WEB / "ortho_32643.jpg", quality=82)
        (WEB / "ortho_32643.json").write_text(json.dumps({"extent": list(src.bounds), "crs": "EPSG:32643"}))
    # NDVI per parcel (from the 4-band image) joined to the parcels
    p = gpd.read_file(DATA / "parcels.gpkg", layer="parcel")
    with rasterio.open(DATA / "ms_4band_1m.tif") as src:
        red, nir = src.read(3).astype(float), src.read(4).astype(float)
        ndvi = np.where(nir + red > 0, (nir - red) / (nir + red), np.nan)
        zones = rasterize(((g.convex_hull, i + 1) for i, g in enumerate(p.geometry)), out_shape=ndvi.shape,
                          transform=src.transform, fill=0, dtype="int32")
    ok = zones > 0
    sums = np.bincount(zones[ok], weights=ndvi[ok], minlength=len(p) + 1)
    cnts = np.bincount(zones[ok], minlength=len(p) + 1)
    p["ndvi"] = np.round(sums[1:] / np.maximum(cnts[1:], 1), 3)
    p["area_m2"] = p.area.round(1)
    p["valid"] = p.is_valid
    keep = ["pid", "khasra_no", "murabba", "killa", "khewat_no", "land_use", "crop", "record_area_m2", "area_m2", "ndvi", "valid", "geometry"]
    p[keep].to_crs(4326).to_file(WEB / "parcels.geojson", driver="GeoJSON", engine="pyogrio",
                                 layer_options={"COORDINATE_PRECISION": 7, "RFC7946": "YES"})
    print("web assets ->", sorted(x.name for x in WEB.iterdir()))


if __name__ == "__main__":
    main()
