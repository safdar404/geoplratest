# 03 · GDAL/OGR: contractor delivery ETL

A contractor delivers a mauza as four files in four formats and two coordinate systems, and one shapefile has lost its `.prj`. This tool merges them into one clean layer with the GDAL/OGR Python API.

| Step | GDAL feature used |
| --- | --- |
| Open SHP, GeoJSON, KML and CSV-with-WKT | `ogr.Open`, `gdal.OpenEx(open_options=["GEOM_POSSIBLE_NAMES=wkt"])` |
| Detect a missing CRS from the extent | `layer.GetExtent()`, `osr.SpatialReference` |
| Reproject to UTM 43N | `osr.CoordinateTransformation` with `OAMS_TRADITIONAL_GIS_ORDER` |
| Fix shapefile field truncation (`record_are`) | field mapping into one schema |
| Repair invalid geometry | `Geometry.MakeValid()` |
| Write one GeoPackage in a transaction | GPKG driver |
| Load PostGIS | `gdal.VectorTranslate` (= `ogr2ogr -f PostgreSQL`) |
| Orthophoto to Cloud Optimized GeoTIFF | `gdal.Translate(format="COG")` with overviews |

```bash
python contractor_etl.py --out out/merged.gpkg
python contractor_etl.py --out out/merged.gpkg --pg "dbname=lrmis user=gis password=gis host=localhost"
pytest tests/
```

The same in plain command-line GDAL:

```bash
ogr2ogr -f GPKG out/m41.gpkg murabba_41.shp -a_srs EPSG:32643 -nln parcel        # assign missing CRS
ogr2ogr -f GPKG -append out/m41.gpkg murabba_42.geojson -t_srs EPSG:32643 -nln parcel
ogr2ogr -f GPKG -append out/m41.gpkg murabba_52.csv -oo GEOM_POSSIBLE_NAMES=wkt -a_srs EPSG:32643 -nln parcel
gdal_translate -of COG -co COMPRESS=JPEG ortho_rgb_0p5m.tif out/ortho_cog.tif
```

**Skills shown:** GDAL/OGR, data formats (Shapefile, GeoJSON, KML, CSV, GeoPackage, GeoTIFF/COG), coordinate transformation, PostGIS loading.
