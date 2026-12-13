# 09 · ArcPy: PLRA Cadastre toolbox for ArcGIS Pro

> **Untested here.** ArcPy needs an ArcGIS Pro licence, so this toolbox is syntax-checked in CI but has not been run. Written for ArcGIS Pro 3.x.

A Python toolbox (`.pyt`) with four tools a cadastral team uses daily:

| Tool | ArcPy used |
| --- | --- |
| Validate Parcel Topology | `CreateFeatureDataset`, `CreateTopology`, `AddRuleToTopology` ("Must Not Overlap (Area)", "Must Not Have Gaps (Area)"), `ValidateTopology`, `ExportTopologyErrors` |
| Area Mismatch Report | `arcpy.da.UpdateCursor` with `SHAPE@AREA`; adds MAP_M2, DIFF_PCT, QA_FLAG |
| Split Parcel By Area | `Polygon.cut()` with bisection to hit the exact share; edit session with `arcpy.da.Editor`; insert cursor for the new part |
| Export Murabba Map Book | `arcpy.mp` map series `exportToPDF` (one page per murabba) |

## Try it

1. In ArcGIS Pro: Catalog pane > Toolboxes > right-click > Add Toolbox > `PLRACadastre.pyt`.
2. Add `data/mauza_421/parcels.gpkg` layer `parcel` to a map, then export it to a file geodatabase (editing needs a geodatabase).
3. Run **Validate Parcel Topology**. Expected: one overlap polygon (41//14 with 41//15) and gap lines around 42//14 and the bow-tie 51//19, plus the outer boundary line that "Must Not Have Gaps" always reports.

The same checks run without a licence in project 01 (GeoPandas) and project 10 (PostGIS), so results can be compared.

**Skills shown:** ArcPy, Python toolboxes, geodatabase topology, data access cursors, edit sessions, `arcpy.mp` map series.
