# 06 · PyProj: GNSS survey and datum transformations

Coordinate work behind every cadastral map: survey intake, accuracy checks and legacy datums.

| Function | Use |
| --- | --- |
| `utm_zone_for(lon, lat)` | Punjab spans two zones: 42N west of 72° E (D.G. Khan, Rajanpur), 43N east (Lahore, Bahawalnagar) |
| `gnss_to_utm(df)` | Batch-transform an RTK survey from WGS 84 to UTM with `always_xy=True` |
| `survey_residuals()` | Distance from each surveyed killa corner to the digital map: the accuracy report |
| `legacy_to_wgs84()` | Kalianpur 1962 (Everest ellipsoid) grids to WGS 84, using PROJ's best-ranked operation |
| `geodesic_area()` | Ellipsoidal area with `pyproj.Geod`, an independent check of map area |
| `distortion()` | Scale factor and area inflation of a projection at a point |

```bash
python gnss_transform.py
pytest tests/
```

What the tests prove: RTK corners land within 10 cm of the map; UTM area differs from geodesic area by under 0.2%; Web Mercator inflates area at Lahore by more than 35%; treating old Kalianpur coordinates as WGS 84 misplaces them by tens of metres.

**Skills shown:** PyProj (Transformer, TransformerGroup, Geod, Proj factors), datums, UTM, GNSS/RTK QA.
