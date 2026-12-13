# 17 · OpenLayers: UTM survey and digitising tool

A web map that works **natively in WGS 84 / UTM zone 43N (EPSG:32643)**, not Web Mercator, so coordinates are survey metres and areas are true ground areas.

- `proj4` registers EPSG:32643; the view, the orthophoto (`ImageStatic`) and all measurements use it.
- Live E/N readout in metres, a metric scale bar.
- **Digitise a parcel** with snapping to existing parcel vertices (`ol/interaction/Snap`, 12 px), as in desktop GIS editing. Area in m² and kanal-marla.
- **Measure a line** in metres, karam and feet.
- Identify a parcel and list its corner coordinates in UTM; invalid parcels are drawn in magenta.
- Optional `ImageWMS` layer from the MapServer service of project 13 (works when that service runs locally).

```bash
python -m http.server 8000     # from the repository root
# open http://localhost:8000/projects/17_openlayers_utm_survey/
```

**Skills shown:** OpenLayers (custom projections with proj4, ImageStatic, Vector, Draw, Snap, ImageWMS, ScaleLine), coordinate systems, web digitising.
