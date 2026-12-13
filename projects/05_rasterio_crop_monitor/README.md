# 05 · Rasterio: crop monitoring and girdawari check

Uses imagery to check the register: does the crop the patwari recorded in the girdawari match what the image shows on that khasra?

| Function | What it does |
| --- | --- |
| `ndvi()` | NDVI = (NIR − Red) / (NIR + Red) from the 4-band image, written as a GeoTIFF |
| `vari()` | VARI = (G − R) / (G + R − B) for RGB-only orthophotos or drone images |
| `zonal_stats()` | Mean and standard deviation per parcel with one `rasterize` + `bincount` (no per-parcel loop, scales to thousands of khasras) |
| `girdawari_check()` | Flags "recorded crop not visible" and "crop visible but recorded bare" |
| `clip_parcel()` | Cuts the orthophoto to one khasra with `rasterio.mask` |
| `to_wgs84()` | Reprojects with `rasterio.warp` for web maps |

```bash
python crop_monitor.py --out out/
pytest tests/
```

Sample output on the demo mauza: 127 parcels consistent, 5 stale girdawari entries flagged.

**Skills shown:** Rasterio (read, write, mask, rasterize, warp), NumPy raster algebra, remote-sensing indices, zonal statistics.
