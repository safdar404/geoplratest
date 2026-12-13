# 19 · ArcGIS Maps SDK for JavaScript: cadastre viewer

> **Untested here.** The SDK loads from `js.arcgis.com`, which the build environment could not reach. It runs when served locally with internet access or from GitHub Pages.

The Esri web stack a land records authority on ArcGIS Enterprise would use:

| Feature | API |
| --- | --- |
| Parcels from GeoJSON (swap the URL for an Enterprise feature service) | `GeoJSONLayer` / `FeatureLayer` |
| Land-use symbology with legend | `UniqueValueRenderer`, `Legend`, `Expand` |
| Khasra labels at large scales only | `labelingInfo` with an Arcade expression, `minScale` |
| Popup with kanal-marla and map-vs-record difference | `popupTemplate.expressionInfos` (Arcade) |
| Orthophoto | `MediaLayer` + `ImageElement` + `ExtentAndCornersGeoreference` |
| Attribute table linked to the map | `FeatureTable` widget |
| Area and count per crop | `queryFeatures` with `outStatistics` and `groupByFieldsForStatistics` |

```bash
python -m http.server 8000     # from the repository root, with internet access
# open http://localhost:8000/projects/19_arcgis_maps_sdk_viewer/
```

To point it at ArcGIS Enterprise, replace the `GeoJSONLayer` with `new FeatureLayer({url: "https://<portal>/server/rest/services/Cadastre/FeatureServer/0"})`; the renderer, popup, table and statistics code stays the same.

**Skills shown:** ArcGIS Maps SDK for JavaScript 4.x, Arcade, renderers, widgets, client-side query statistics.
