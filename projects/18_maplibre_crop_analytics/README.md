# 18 · MapLibre GL / Mapbox GL JS: 3D crop analytics

A WebGL map where each parcel is extruded by its NDVI (vegetation index from project 05), coloured by crop or by NDVI, over the orthophoto.

- `fill-extrusion` layer with data-driven height and colour (MapLibre style expressions: `match`, `interpolate`, `case`, `feature-state`).
- Crop filter with acreage per crop (`setFilter`), 2D/3D switch (`easeTo` pitch), hover highlight with feature state.
- Image source for the orthophoto; no external tiles or tokens needed.

**MapLibre vs Mapbox GL JS:** MapLibre GL JS is the open-source fork of Mapbox GL JS v1. The API used here is the same; to run on Mapbox, load `mapbox-gl.js`, set `mapboxgl.accessToken`, and replace `maplibregl.` with `mapboxgl.`.

```bash
python -m http.server 8000     # from the repository root
# open http://localhost:8000/projects/18_maplibre_crop_analytics/
```

**Skills shown:** MapLibre GL / Mapbox GL JS, WebGL vector rendering, style expressions, 3D extrusion, feature state.
