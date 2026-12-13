# 16 · Leaflet: citizen parcel finder

A light, mobile-friendly public viewer, the kind of map a land records authority puts on its citizen portal.

- Search by khasra (`41//8`) or khewat (`k 12`); a khewat search highlights every parcel of the holding.
- Tap the map to identify the parcel under a point (point-in-polygon in the browser).
- Area in kanal and marla, with the difference from the record area.
- Measure distances in metres, yards and karam (1 karam = 5.5 ft).
- 0.5 m orthophoto as an image overlay, labels that appear only when zoomed in, and a land-use legend.

```bash
# from the repository root
python -m http.server 8000
# open http://localhost:8000/projects/16_leaflet_citizen_viewer/
```

Uses `data/mauza_421/web/` (built by `python data/make_web_assets.py`). The published demo page embeds the same data in one file (`tools/build_standalone.py`).

**Skills shown:** Leaflet (GeoJSON layers, image overlays, tooltips, events, scale), client-side spatial queries, accessible mobile UI.
