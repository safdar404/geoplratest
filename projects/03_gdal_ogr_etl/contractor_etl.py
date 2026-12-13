"""
GDAL/OGR ETL: turn a contractor's mixed delivery into one clean layer.

The delivery (data/mauza_421/contractor_delivery) has one file per murabba in four
formats and two coordinate systems, and the shapefile has lost its .prj:

    murabba_41.shp      UTM 43N, no .prj
    murabba_42.geojson  WGS 84
    murabba_51.kml      WGS 84, attributes partly lost
    murabba_52.csv      WKT text in UTM 43N

This script uses the GDAL/OGR Python API directly (osgeo.ogr, osgeo.osr, osgeo.gdal):
  1. opens each file with the right driver (CSV with GEOM_POSSIBLE_NAMES=wkt)
  2. detects a missing CRS from the coordinate ranges and assigns it
  3. reprojects to EPSG:32643 with OAMS_TRADITIONAL_GIS_ORDER axis order
  4. maps field names to one schema (shapefile truncation: record_are -> record_area_m2)
  5. repairs invalid geometry with MakeValid and logs it
  6. writes one GeoPackage layer, and optionally loads PostGIS with gdal.VectorTranslate
  7. turns the orthophoto into a Cloud Optimized GeoTIFF with overviews

    python contractor_etl.py --out out/merged.gpkg [--pg "dbname=lrmis user=gis password=gis host=localhost"]
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from osgeo import gdal, ogr, osr

gdal.UseExceptions()
DATA = Path(__file__).resolve().parents[2] / "data" / "mauza_421"
DELIVERY = DATA / "contractor_delivery"
log = logging.getLogger("etl")

TARGET = osr.SpatialReference()
TARGET.ImportFromEPSG(32643)
TARGET.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)

FIELD_MAP = {"record_are": "record_area_m2", "record_area_m2": "record_area_m2", "khasra_no": "khasra_no",
             "khewat_no": "khewat_no", "murabba": "murabba", "killa": "killa", "land_use": "land_use",
             "pid": "pid", "Name": "khasra_no"}
SCHEMA = [("pid", ogr.OFTString), ("khasra_no", ogr.OFTString), ("murabba", ogr.OFTInteger),
          ("killa", ogr.OFTInteger), ("khewat_no", ogr.OFTInteger), ("land_use", ogr.OFTString),
          ("record_area_m2", ogr.OFTReal), ("source_file", ogr.OFTString), ("qa_note", ogr.OFTString)]


def open_source(path: Path) -> ogr.DataSource:
    if path.suffix.lower() == ".csv":
        return gdal.OpenEx(str(path), gdal.OF_VECTOR, open_options=["GEOM_POSSIBLE_NAMES=wkt", "KEEP_GEOM_COLUMNS=NO"])
    return ogr.Open(str(path))


def guess_srs(layer: ogr.Layer) -> osr.SpatialReference:
    """Use the declared CRS if there is one; otherwise infer it from the extent."""
    srs = layer.GetSpatialRef()
    if srs is not None:
        return srs
    minx, maxx, miny, maxy = layer.GetExtent()
    guess = osr.SpatialReference()
    if -180 <= minx <= 180 and -90 <= miny <= 90:
        guess.ImportFromEPSG(4326)
    elif 166_000 <= minx <= 834_000 and 0 <= miny <= 9_400_000:
        guess.ImportFromEPSG(32643)        # plausible UTM; zone 43N for central and east Punjab
    else:
        raise ValueError(f"cannot infer CRS from extent {minx, miny, maxx, maxy}")
    log.warning("%s: no CRS declared, assumed EPSG:%s from coordinate range", layer.GetName(), guess.GetAuthorityCode(None))
    return guess


def merge(sources: list[Path], out_gpkg: Path) -> dict:
    out_gpkg.parent.mkdir(parents=True, exist_ok=True)
    if out_gpkg.exists():
        out_gpkg.unlink()
    drv = ogr.GetDriverByName("GPKG")
    dst = drv.CreateDataSource(str(out_gpkg))
    out = dst.CreateLayer("parcel", TARGET, ogr.wkbPolygon)
    for name, ftype in SCHEMA:
        out.CreateField(ogr.FieldDefn(name, ftype))
    stats = {"features": 0, "repaired": 0, "by_file": {}}
    dst.StartTransaction()
    for src_path in sources:
        ds = open_source(src_path)
        lyr = ds.GetLayer(0)
        src_srs = guess_srs(lyr)
        src_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        ct = osr.CoordinateTransformation(src_srs, TARGET)
        defn = lyr.GetLayerDefn()
        names = [defn.GetFieldDefn(i).GetName() for i in range(defn.GetFieldCount())]
        n = 0
        for f in lyr:
            g = f.GetGeometryRef().Clone()
            g.FlattenTo2D()
            g.Transform(ct)
            note = ""
            if not g.IsValid():
                g = g.MakeValid()
                if g.GetGeometryType() != ogr.wkbPolygon:       # keep the largest part
                    parts = [g.GetGeometryRef(i) for i in range(g.GetGeometryCount())]
                    g = max((p for p in parts if p.GetGeometryType() == ogr.wkbPolygon), key=lambda p: p.GetArea()).Clone()
                note = "geometry repaired with MakeValid"
                stats["repaired"] += 1
            o = ogr.Feature(out.GetLayerDefn())
            o.SetGeometry(g)
            for src_name in names:
                tgt = FIELD_MAP.get(src_name)
                if tgt and f.GetField(src_name) not in (None, ""):
                    o.SetField(tgt, f.GetField(src_name))
            o.SetField("source_file", src_path.name)
            o.SetField("qa_note", note)
            out.CreateFeature(o)
            n += 1
        stats["by_file"][src_path.name] = n
        stats["features"] += n
    dst.CommitTransaction()
    dst = None
    return stats


def load_postgis(gpkg: Path, pg: str, table: str = "contractor_parcel") -> None:
    """Same as: ogr2ogr -f PostgreSQL PG:"..." merged.gpkg -nln contractor_parcel -overwrite"""
    gdal.VectorTranslate(f"PG:{pg}", str(gpkg), format="PostgreSQL", layerName=table,
                         accessMode="overwrite", layerCreationOptions=["GEOMETRY_NAME=geom", "SPATIAL_INDEX=GIST"])


def make_cog(src: Path, dst: Path) -> dict:
    """Cloud Optimized GeoTIFF: internal tiles + overviews, readable over HTTP range requests."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    gdal.Translate(str(dst), str(src), format="COG", creationOptions=["COMPRESS=JPEG", "QUALITY=85", "OVERVIEWS=AUTO"])
    info = gdal.Info(str(dst), format="json")
    return {"size": info["size"], "overviews": len(info["bands"][0].get("overviews", [])),
            "layout": info.get("metadata", {}).get("IMAGE_STRUCTURE", {}).get("LAYOUT")}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("out/merged.gpkg"))
    ap.add_argument("--pg", help='libpq string, e.g. "dbname=lrmis user=gis password=gis host=localhost"')
    a = ap.parse_args()
    files = sorted(p for p in DELIVERY.iterdir() if p.suffix.lower() in (".shp", ".geojson", ".kml", ".csv"))
    stats = merge(files, a.out)
    log.info("merged %s features from %s, repaired %s", stats["features"], stats["by_file"], stats["repaired"])
    if a.pg:
        load_postgis(a.out, a.pg)
        log.info("loaded into PostGIS table contractor_parcel")
    cog = make_cog(DATA / "ortho_rgb_0p5m.tif", a.out.parent / "ortho_cog.tif")
    log.info("COG written: %s", cog)


if __name__ == "__main__":
    main()
