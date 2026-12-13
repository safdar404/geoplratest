"""
Network analysis with NetworkX + GeoPandas: citizens' access to land-record services.

  build_graph()        node the road lines at every crossing (unary_union) and weight edges
                       by travel time from each road's speed
  closest_facility()   for every parcel, the fastest route to the nearest facility of a type
  service_area()       roads reachable within N minutes of a facility (an isochrone)
  route_geometry()     the route as a LineString for the map

The same ideas as ArcGIS Network Analyst (Closest Facility, Service Area) or pgRouting.

    python access_analysis.py --facility record_centre --minutes 5
"""
from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

DATA = Path(__file__).resolve().parents[2] / "data" / "mauza_421"
WALK_KMH = 4.0          # from a parcel to the nearest road, on foot


def build_graph(roads: gpd.GeoDataFrame) -> nx.Graph:
    noded = unary_union(roads.geometry.tolist())                     # splits lines where they cross
    G = nx.Graph()
    for seg in getattr(noded, "geoms", [noded]):
        speed = roads.loc[roads.distance(seg.interpolate(0.5, normalized=True)).idxmin(), "speed_kmh"]
        coords = list(seg.coords)
        for a, b in zip(coords[:-1], coords[1:]):
            a, b = tuple(np.round(a, 2)), tuple(np.round(b, 2))
            length = Point(a).distance(Point(b))
            G.add_edge(a, b, length=length, minutes=length / (speed * 1000 / 60))
    return G


def nearest_node(G: nx.Graph, pt: Point):
    nodes = np.array(list(G.nodes))
    i = int(((nodes - (pt.x, pt.y)) ** 2).sum(1).argmin())
    return tuple(nodes[i]), float(np.hypot(*(nodes[i] - (pt.x, pt.y))))


def closest_facility(G, parcels: gpd.GeoDataFrame, facilities: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    fac_nodes = {nearest_node(G, f)[0]: name for f, name in zip(facilities.geometry, facilities.name)}
    # one multi-source Dijkstra from all facilities at once: cost is the same for every parcel
    dist, paths = nx.multi_source_dijkstra(G, set(fac_nodes), weight="minutes")
    rows = []
    for k, geom in zip(parcels.khasra_no, parcels.geometry):
        node, walk_m = nearest_node(G, geom.representative_point())
        path = paths[node]
        rows.append({"khasra_no": k, "facility": fac_nodes[path[0]],
                     "minutes": round(dist[node] + walk_m / (WALK_KMH * 1000 / 60), 1),
                     "road_km": round(sum(G[a][b]["length"] for a, b in zip(path[:-1], path[1:])) / 1000, 2),
                     "geometry": geom})
    return gpd.GeoDataFrame(rows, crs=parcels.crs)


def service_area(G, facility: Point, minutes: float) -> gpd.GeoDataFrame:
    src, _ = nearest_node(G, facility)
    reach = nx.single_source_dijkstra_path_length(G, src, cutoff=minutes, weight="minutes")
    edges = [LineString([a, b]) for a, b in G.edges if a in reach and b in reach]
    return gpd.GeoDataFrame({"minutes_max": [minutes] * len(edges)}, geometry=edges, crs="EPSG:32643")


def route_geometry(G, a: Point, b: Point) -> LineString:
    path = nx.shortest_path(G, nearest_node(G, a)[0], nearest_node(G, b)[0], weight="minutes")
    return LineString(path)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--facility", default="record_centre")
    ap.add_argument("--minutes", type=float, default=5)
    ap.add_argument("--out", type=Path, default=Path("out"))
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    gpkg = DATA / "parcels.gpkg"
    roads, fac = gpd.read_file(gpkg, layer="road"), gpd.read_file(gpkg, layer="facility")
    parcels = gpd.read_file(gpkg, layer="parcel_truth")
    G = build_graph(roads)
    target = fac[fac["type"] == a.facility]          # fac.type would be the geometry type
    cf = closest_facility(G, parcels, target)
    cf.to_file(a.out / "access.gpkg", layer="parcel_access", engine="pyogrio")
    sa = service_area(G, target.geometry.iloc[0], a.minutes)
    sa.to_file(a.out / "access.gpkg", layer="service_area", engine="pyogrio")
    print(f"Graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
    print(f"Travel time to {target.name.iloc[0]}: median {cf.minutes.median()} min, "
          f"worst {cf.minutes.max()} min ({cf.loc[cf.minutes.idxmax(), 'khasra_no']})")
    print(f"Road length within {a.minutes} min: {sa.length.sum() / 1000:.2f} km")


if __name__ == "__main__":
    main()
