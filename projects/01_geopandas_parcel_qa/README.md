# 01 · GeoPandas: cadastral parcel QA

Checks a mauza's parcels against the six topology and record rules a land records authority runs before notification.

| Rule | How it is checked | Severity |
| --- | --- | --- |
| Invalid geometry | `GeoSeries.is_valid` + `explain_validity` | error |
| Duplicate parcel ID | `duplicated("khasra_no")` | error |
| No record link | khewat number not in `khewat.csv` | error |
| Overlap > 5 m² | `sjoin(predicate="intersects")` then intersection area | error |
| Gap > 12 m² | mauza boundary minus `unary_union` of parcels | error |
| Map vs record area > 5% | `area` vs `record_area_m2` | warning |

```bash
python parcel_qa.py --out out/
pytest tests/
```

Outputs: `out/qa_report.csv`, `out/qa_errors.gpkg` (open in QGIS or ArcGIS Pro) and `out/qa_map.png`.

**Skills shown:** GeoPandas, spatial joins with the spatial index, overlay, CRS handling (EPSG:32643), Shapely validity.
