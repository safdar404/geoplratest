import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import crop_monitor as cm  # noqa: E402

P = gpd.read_file(cm.DATA / "parcels.gpkg", layer="parcel_truth")


def test_ndvi_separates_crops_from_bare_land():
    nd, prof = cm.ndvi(cm.DATA / "ms_4band_1m.tif")
    s = cm.zonal_stats(nd, prof, P).assign(crop=P.crop.values)
    veg = s[s.crop.isin(["wheat", "sugarcane", "berseem"])].ndvi_mean
    bare = s[s.crop.isin(["ploughed", "stubble", "built_up"])].ndvi_mean
    assert veg.min() > bare.max()
    assert (s.pixels > 0).all()


def test_girdawari_flags_stale_entries():
    nd, prof = cm.ndvi(cm.DATA / "ms_4band_1m.tif")
    s = cm.zonal_stats(nd, prof, P)
    rec = P.crop.copy()
    idx = P.index[P.crop == "ploughed"][:3]
    rec.loc[idx] = "wheat"
    out = cm.girdawari_check(s, rec)
    assert set(out.loc[idx, "status"]) == {"recorded crop not visible"}
    assert (out.status == "consistent").sum() == len(P) - 3


def test_clip_and_reproject(tmp_path):
    g = P[P.khasra_no == "41//8"].geometry.iloc[0]
    h, w = cm.clip_parcel(cm.DATA / "ortho_rgb_0p5m.tif", g, tmp_path / "c.tif")
    assert 110 < h < 130 and 125 < w < 145                       # ~60 x 67 m at 0.5 m
    cm.to_wgs84(tmp_path / "c.tif", tmp_path / "w.tif")
    with rasterio.open(tmp_path / "w.tif") as r:
        assert r.crs.to_epsg() == 4326 and 74 < r.bounds.left < 74.5
