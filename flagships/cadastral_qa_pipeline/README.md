# Flagship A · Cadastral QA pipeline

From a contractor's raw delivery to a notification-ready mauza, in one reproducible command. It chains the single-library projects into the workflow a cadastral QA team runs before a mauza is notified.

| Step | Library | What happens on the demo delivery |
| --- | --- | --- |
| 1 Ingest | GDAL/OGR (project 03) | 4 files, 4 formats, 2 CRSs, a missing `.prj` → 132 parcels in UTM 43N |
| 2 Enrich | pandas | KML lost record area and land use → filled from the LRMIS register extract by khasra |
| 3 Validate | Fiona (project 04) | schema, khasra format, closed rings, Punjab envelope: 132 valid |
| 4 QA before | GeoPandas (project 01) | 9 issues: invalid ring, duplicate ID, overlap, gap, unlinked parcel, 4 area mismatches |
| 5 Auto-fix | Shapely (project 02) | repair the bow-tie, snap slipped vertices (overlap and gap), renumber the duplicate |
| 6 QA after | GeoPandas | 4 issues left, all needing the register or a field visit |
| 7 Crop check | Rasterio (project 05) | NDVI per parcel against the recorded crop |
| 8 Publish | GDAL | optional load into PostGIS (`--pg`) |
| 9 Report | HTML | one self-contained file: before/after maps, rule table, review list, fix log |

```bash
python pipeline.py --out out/            # open out/qa_report.html
python pipeline.py --out out/ --pg "dbname=lrmis user=gis password=gis host=localhost"
pytest tests/
```

Design choices worth explaining in an interview:

- **Geometry from the contractor, attributes from the register.** The register is the legal record, so missing attributes are filled from it, never invented.
- **Fix only what is safe to fix by rule.** Slivers under 5 m and self-intersections are fixed automatically and logged; record-area mismatches and unlinked parcels go to a person.
- **One report a supervisor can read.** Before/after maps and a list of what needs a decision, not a log dump.

**Skills shown:** end-to-end GIS data pipelines, GDAL, Fiona, GeoPandas, Shapely, Rasterio, PostGIS, automated reporting.
