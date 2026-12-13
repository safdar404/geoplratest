"""
Rasterio: crop monitoring per parcel (girdawari check from imagery).

  ndvi()          NDVI = (NIR - Red) / (NIR + Red) from the 4-band image -> GeoTIFF
  vari()          VARI = (G - R) / (G + R - B) from an RGB orthophoto (no NIR band needed)
  zonal_stats()   mean / std NDVI per parcel, rasterising parcel ids on the image grid
  girdawari_check() compare the crop the patwari recorded with what the image shows
  clip_parcel()   cut the orthophoto to one khasra (rasterio.mask)
  to_wgs84()      reproject a raster with rasterio.warp for web maps

    python crop_monitor.py --out out/
"""
from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.mask import mask
from rasterio.warp import Resampling, calculate_default_transform, reproject

DATA = Path(__file__).resolve().parents[2] / "data" / "mauza_421"
VEGETATED = {"wheat", "young_wheat", "mustard", "sugarcane", "berseem", "orchard"}
BARE = {"stubble", "ploughed", "fallow", "built_up"}


def ndvi(ms_path: Path, out: Path | None = None) -> tuple[np.ndarray, dict]:
    with rasterio.open(ms_path) as src:
        red = src.read(3).astype("float32")
        nir = src.read(4).astype("float32")
        prof = src.profile
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.where(nir + red > 0, (nir - red) / (nir + red), np.nan).astype("float32")
    if out:
        prof.update(count=1, dtype="float32", nodata=np.nan, compress="deflate")
        with rasterio.open(out, "w", **prof) as dst:
            dst.write(v, 1)
            dst.set_band_description(1, "NDVI")
    return v, prof


def vari(rgb_path: Path) -> tuple[np.ndarray, dict]:
    with rasterio.open(rgb_path) as src:
        r, g, b = (src.read(i).astype("float32") for i in (1, 2, 3))
        prof = src.profile
    with np.errstate(divide="ignore", invalid="ignore"):
        den = g + r - b
        v = np.where(np.abs(den) > 1, (g - r) / den, np.nan)
    return np.clip(v, -1, 1).astype("float32"), prof


def zonal_stats(index: np.ndarray, prof: dict, parcels: gpd.GeoDataFrame, name: str = "ndvi") -> pd.DataFrame:
    """One rasterise + bincount: fast for thousands of parcels (no per-parcel loop)."""
    zones = rasterize(((g, i + 1) for i, g in enumerate(parcels.geometry)), out_shape=index.shape,
                      transform=prof["transform"], fill=0, dtype="int32", all_touched=False)
    ok = (zones > 0) & np.isfinite(index)
    z, v = zones[ok], index[ok].astype("float64")
    n = np.bincount(z, minlength=len(parcels) + 1)
    s = np.bincount(z, weights=v, minlength=len(parcels) + 1)
    s2 = np.bincount(z, weights=v * v, minlength=len(parcels) + 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = s / n
        std = np.sqrt(np.maximum(s2 / n - mean ** 2, 0))
    return pd.DataFrame({"khasra_no": parcels.khasra_no.values, f"{name}_mean": mean[1:].round(3),
                         f"{name}_std": std[1:].round(3), "pixels": n[1:]})


def girdawari_check(stats: pd.DataFrame, recorded_crop: pd.Series, threshold: float = 0.30) -> pd.DataFrame:
    """Flag parcels where the recorded crop and the image disagree."""
    df = stats.assign(recorded_crop=recorded_crop.values)
    seen_veg = df.ndvi_mean >= threshold
    claims_veg = df.recorded_crop.isin(VEGETATED)
    df["status"] = np.where(seen_veg == claims_veg, "consistent",
                            np.where(claims_veg, "recorded crop not visible", "crop visible but recorded bare"))
    return df


def clip_parcel(raster: Path, parcel_geom, out: Path) -> tuple[int, int]:
    with rasterio.open(raster) as src:
        img, tr = mask(src, [parcel_geom], crop=True, nodata=0)
        prof = src.profile | {"height": img.shape[1], "width": img.shape[2], "transform": tr, "nodata": 0}
    with rasterio.open(out, "w", **prof) as dst:
        dst.write(img)
    return img.shape[1], img.shape[2]


def to_wgs84(src_path: Path, dst_path: Path) -> str:
    with rasterio.open(src_path) as src:
        tr, w, h = calculate_default_transform(src.crs, "EPSG:4326", src.width, src.height, *src.bounds)
        prof = src.profile | {"crs": "EPSG:4326", "transform": tr, "width": w, "height": h}
        with rasterio.open(dst_path, "w", **prof) as dst:
            for b in range(1, src.count + 1):
                reproject(rasterio.band(src, b), rasterio.band(dst, b), resampling=Resampling.bilinear)
        return dst_path.name


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("out"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    parcels = gpd.read_file(DATA / "parcels.gpkg", layer="parcel_truth")
    nd, prof = ndvi(DATA / "ms_4band_1m.tif", a.out / "ndvi.tif")
    stats = zonal_stats(nd, prof, parcels)
    # The register's girdawari: copy of the true crop with 5 entries deliberately stale
    recorded = parcels.crop.copy()
    stale = parcels.index[parcels.crop.isin(["ploughed", "stubble"])][:5]
    recorded.loc[stale] = "sugarcane"
    report = girdawari_check(stats, recorded)
    report.to_csv(a.out / "girdawari_check.csv", index=False)
    vr, vprof = vari(DATA / "ortho_rgb_0p5m.tif")
    vstats = zonal_stats(vr, vprof, parcels, "vari")
    print(report.status.value_counts().to_string())
    print("NDVI vs VARI correlation per parcel:", round(np.corrcoef(stats.ndvi_mean, vstats.vari_mean)[0, 1], 2))
    print("Clipped 41//8:", clip_parcel(DATA / "ortho_rgb_0p5m.tif", parcels[parcels.khasra_no == "41//8"].geometry.iloc[0],
                                         a.out / "khasra_41_8.tif"), "pixels")
    print("Reprojected:", to_wgs84(a.out / "ndvi.tif", a.out / "ndvi_wgs84.tif"))


if __name__ == "__main__":
    main()
