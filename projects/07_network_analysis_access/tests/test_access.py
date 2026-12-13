import sys
from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import access_analysis as aa  # noqa: E402

GPKG = aa.DATA / "parcels.gpkg"
ROADS = gpd.read_file(GPKG, layer="road")
FAC = gpd.read_file(GPKG, layer="facility")
G = aa.build_graph(ROADS)


def test_graph_is_noded_and_connected():
    import networkx as nx
    assert nx.is_connected(G)
    assert G.number_of_nodes() > len(ROADS)              # crossings became nodes


def test_toy_network_prefers_fast_road():
    roads = gpd.GeoDataFrame({"speed_kmh": [40, 40, 10]}, geometry=[
        LineString([(0, 0), (0, 1000)]), LineString([(0, 1000), (1000, 1000)]), LineString([(0, 0), (1000, 1000)])],
        crs=32643)
    g = aa.build_graph(roads)
    route = aa.route_geometry(g, aa.Point(0, 0), aa.Point(1000, 1000))
    assert route.length > 1900                           # 2 km at 40 km/h beats 1.4 km at 10 km/h


def test_every_parcel_gets_a_facility():
    parcels = gpd.read_file(GPKG, layer="parcel_truth")
    cf = aa.closest_facility(G, parcels, FAC)
    assert len(cf) == len(parcels) and cf.minutes.gt(0).all()
    assert set(cf.facility) <= set(FAC.name)


def test_service_area_grows_with_time():
    f = FAC.geometry.iloc[0]
    assert aa.service_area(G, f, 2).length.sum() < aa.service_area(G, f, 6).length.sum()
