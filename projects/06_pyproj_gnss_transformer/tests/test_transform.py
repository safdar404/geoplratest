import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gnss_transform as gt  # noqa: E402


def test_zone_choice_for_punjab():
    assert gt.utm_zone_for(74.36, 31.52) == 32643      # Lahore
    assert gt.utm_zone_for(70.64, 30.05) == 32642      # Dera Ghazi Khan, west of 72 E


def test_rtk_corners_land_on_map_within_10cm():
    utm = gt.gnss_to_utm(pd.read_csv(gt.DATA / "gnss_corners.csv"))
    truth = gpd.read_file(gt.DATA / "parcels.gpkg", layer="parcel_truth")
    verts = np.array([c for g in truth.geometry for c in g.exterior.coords])
    res = gt.survey_residuals(utm, verts)
    assert res.residual_m.max() < 0.10


def test_geodesic_area_matches_utm_area():
    truth = gpd.read_file(gt.DATA / "parcels.gpkg", layer="parcel_truth")
    utm_area = truth.geometry.iloc[0].area
    geo_area = gt.geodesic_area(truth.iloc[[0]].to_crs(4326).geometry.iloc[0])
    assert abs(utm_area - geo_area) / geo_area < 0.002          # UTM scale error < 0.2%


def test_web_mercator_inflates_area_at_lahore():
    assert gt.distortion(3857, 74.36, 31.52)["areal_scale"] > 1.35
    assert abs(gt.distortion(32643, 74.36, 31.52)["areal_scale"] - 1) < 0.002


def test_legacy_datum_shift_is_large():
    lon, lat, desc, acc = gt.legacy_to_wgs84(431500.0, 3492700.0)
    t = gt.Transformer.from_crs(32643, 4326, always_xy=True)
    lon2, lat2 = t.transform(431500.0, 3492700.0)
    _, _, d = gt.GEOD.inv(lon, lat, lon2, lat2)
    assert d > 50          # treating Kalianpur coordinates as WGS 84 would misplace them by tens of metres
