# 04 · Fiona: streaming validator for large deliveries

Validates vector files one record at a time, so a multi-gigabyte district delivery never has to fit in memory. Valid records and rejects (with reasons) go to separate GeoPackage layers.

Checks per record: required fields and types, `murabba//killa[/sub]` khasra format, polygon geometry with a closed ring, coordinates inside a Punjab envelope (UTM 43N or WGS 84).

It also shows a common real-world trap: **Urdu owner names in shapefiles**. Writing with `encoding="utf-8"` creates the `.cpg` file, so ArcGIS and QGIS show محمد اسلم instead of question marks.

```bash
python stream_validator.py ../../data/mauza_421/contractor_delivery/murabba_41.shp --out out/validated.gpkg
pytest tests/
```

**Skills shown:** Fiona (streaming reads and writes, schemas, multi-layer GeoPackage, encodings), data validation contracts.
