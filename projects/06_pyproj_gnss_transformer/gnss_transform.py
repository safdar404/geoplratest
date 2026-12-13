"""
PyProj: coordinate work a cadastral GIS team does every week.

  utm_zone_for()       pick UTM 42N or 43N for any point in Punjab (zone edge at 72 deg E)
  gnss_to_utm()        batch-transform an RTK survey (WGS 84 lat/lon) to UTM, any zone
  survey_residuals()   compare surveyed corners with the digital map (accuracy check)
  legacy_to_wgs84()    old Survey of Pakistan grids (Kalianpur 1962, Everest ellipsoid) to WGS 84,
                       choosing the most accurate transformation PROJ knows
  geodesic_area()      area on the ellipsoid with pyproj.Geod (independent check of map area)
  distortion()         scale factor and area inflation of a projection at a point (why not Web Mercator)

    python gnss_transform.py
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import CRS, Geod, Proj, Transformer
from pyproj.transformer import TransformerGroup

DATA = Path(__file__).resolve().parents[2] / "data" / "mauza_421"
WGS84 = CRS.from_epsg(4326)
GEOD = Geod(ellps="WGS84")


def utm_zone_for(lon: float, lat: float) -> int:
    """EPSG code of the northern-hemisphere WGS 84 UTM zone for a point."""
    zone = int((lon + 180) // 6) + 1
    return 32600 + zone if lat >= 0 else 32700 + zone


def gnss_to_utm(df: pd.DataFrame, lon="lon", lat="lat", epsg: int | None = None) -> pd.DataFrame:
    epsg = epsg or utm_zone_for(df[lon].mean(), df[lat].mean())
    t = Transformer.from_crs(WGS84, CRS.from_epsg(epsg), always_xy=True)      # always_xy: lon, lat order
    e, n = t.transform(df[lon].to_numpy(), df[lat].to_numpy())
    return df.assign(easting=np.round(e, 3), northing=np.round(n, 3), epsg=epsg)


def survey_residuals(survey_utm: pd.DataFrame, map_vertices: np.ndarray) -> pd.DataFrame:
    """Distance from each surveyed corner to the nearest map vertex."""
    pts = survey_utm[["easting", "northing"]].to_numpy()
    d = np.sqrt(((pts[:, None, :] - map_vertices[None, :, :]) ** 2).sum(-1)).min(1)
    return survey_utm.assign(residual_m=np.round(d, 3))


def legacy_to_wgs84(x, y, src_epsg: int = 24313):
    """Kalianpur 1962 / UTM 43N -> WGS 84. PROJ ranks the candidate operations;
    we take the best one available and report its stated accuracy."""
    group = TransformerGroup(src_epsg, 4326, always_xy=True)
    known = [t for t in group.transformers if t.accuracy and t.accuracy > 0]
    best = min(known, key=lambda t: t.accuracy) if known else group.transformers[0]
    lon, lat = best.transform(x, y)
    return lon, lat, best.description, best.accuracy


def geodesic_area(poly_wgs84) -> float:
    area, _ = GEOD.geometry_area_perimeter(poly_wgs84)
    return abs(area)


def distortion(epsg: int, lon: float, lat: float) -> dict:
    f = Proj(CRS.from_epsg(epsg)).get_factors(lon, lat)
    return {"epsg": epsg, "scale": round(f.meridional_scale, 5), "areal_scale": round(f.areal_scale, 4),
            "convergence_deg": round(f.meridian_convergence, 4)}


def main() -> None:
    gnss = pd.read_csv(DATA / "gnss_corners.csv")
    utm = gnss_to_utm(gnss)
    truth = gpd.read_file(DATA / "parcels.gpkg", layer="parcel_truth")
    verts = np.array([c for g in truth.geometry for c in g.exterior.coords])
    res = survey_residuals(utm, verts)
    print(f"{len(res)} RTK corners -> EPSG:{utm.epsg.iloc[0]}; residual to map: "
          f"mean {res.residual_m.mean() * 100:.1f} cm, max {res.residual_m.max() * 100:.1f} cm")
    for name, lon, lat in (("Lahore", 74.3587, 31.5204), ("Dera Ghazi Khan", 70.64, 30.05), ("Bahawalnagar", 73.27, 29.99)):
        print(f"{name:16s} -> EPSG:{utm_zone_for(lon, lat)}")
    lon, lat, desc, acc = legacy_to_wgs84(431500.0, 3492700.0)
    print(f"Kalianpur 1962 / UTM 43N (431500, 3492700) -> {lon:.6f}, {lat:.6f} via '{desc}' (accuracy: {str(acc) + " m" if acc and acc > 0 else "not stated in the PROJ database"})")
    p = truth.iloc[[10]].to_crs(4326).geometry.iloc[0]
    print(f"Khasra {truth.khasra_no.iloc[10]}: UTM area {truth.geometry.iloc[10].area:.1f} m2, geodesic {geodesic_area(p):.1f} m2")
    for epsg in (32643, 3857):
        print("Distortion at Lahore:", distortion(epsg, 74.3587, 31.5204))


if __name__ == "__main__":
    main()
