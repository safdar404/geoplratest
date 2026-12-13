import sys
from pathlib import Path

import geopandas as gpd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import contractor_etl as etl  # noqa: E402


def test_merge_all_four_formats(tmp_path):
    files = sorted(p for p in etl.DELIVERY.iterdir() if p.suffix in (".shp", ".geojson", ".kml", ".csv"))
    stats = etl.merge(files, tmp_path / "m.gpkg")
    assert stats["features"] == 132 and len(stats["by_file"]) == 4
    assert stats["repaired"] == 1                                   # the bow-tie parcel
    merged = gpd.read_file(tmp_path / "m.gpkg")
    truth = gpd.read_file(etl.DATA / "parcels.gpkg", layer="parcel_truth")
    assert merged.crs.to_epsg() == 32643 and merged.is_valid.all()
    # reprojected WGS 84 files land back on the truth within 1 cm
    a = merged.total_bounds - truth.total_bounds
    assert abs(a).max() < 0.01
    assert merged.record_area_m2.notna().sum() >= 99                # KML lost it; others mapped incl. shapefile 'record_are'


def test_cog(tmp_path):
    info = etl.make_cog(etl.DATA / "ortho_rgb_0p5m.tif", tmp_path / "c.tif")
    assert info["layout"] == "COG" and info["overviews"] >= 2
