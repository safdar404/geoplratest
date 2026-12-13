# 07 · Network analysis: access to land-record services

How long does it take a landowner to reach the Arazi Record Centre? Closest-facility and service-area analysis on the road network, with NetworkX and GeoPandas.

| Step | Method |
| --- | --- |
| Build a routable graph | `unary_union` nodes the road lines at every crossing; edge cost = length ÷ road speed |
| Closest facility for every parcel | One multi-source Dijkstra from all facilities, plus walking time to the nearest road |
| Service area (isochrone) | `single_source_dijkstra_path_length(cutoff=minutes)` |
| Route geometry | `shortest_path` as a LineString for the map |

```bash
python access_analysis.py --facility record_centre --minutes 5
python access_analysis.py --facility patwar_khana --minutes 2
pytest tests/
```

The same analysis in ArcGIS is Network Analyst (Closest Facility, Service Area), and in PostGIS it is pgRouting (`pgr_dijkstra`, `pgr_drivingDistance`).

**Skills shown:** network analysis, graph algorithms, GeoPandas, Shapely noding.
