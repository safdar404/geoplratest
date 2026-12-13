import folium
import streamlit as st
from streamlit_folium import st_folium

import access_analysis as aa
from gisapp.common import add_highlight, add_parcels, base_map, layer, page_header, parcels, status

page_header("Access to land-record services", "Project 07", "NetworkX, GeoPandas")
status("tested", "Tested: noded, connected road graph; fastest-route logic; closest facility for every parcel; isochrones.")

roads, fac, truth = layer("road"), layer("facility"), parcels("parcel_truth")
G = aa.build_graph(roads)
c1, c2 = st.columns(2)
kind = c1.selectbox("Facility", sorted(fac["type"].unique()), format_func=lambda t: fac[fac["type"] == t].name.iloc[0])
minutes = c2.slider("Service area (minutes by road)", 1.0, 10.0, 5.0, .5)
target = fac[fac["type"] == kind]
cf = aa.closest_facility(G, truth, target)
sa = aa.service_area(G, target.geometry.iloc[0], minutes)

k = st.columns(4)
k[0].metric("Graph", f"{G.number_of_nodes()} nodes / {G.number_of_edges()} edges")
k[1].metric("Median travel time", f"{cf.minutes.median():.1f} min")
k[2].metric("Worst parcel", f"{cf.minutes.max():.1f} min", cf.loc[cf.minutes.idxmax(), "khasra_no"], delta_color="off")
k[3].metric(f"Roads within {minutes:g} min", f"{sa.length.sum() / 1000:.2f} km")

m = base_map(16)
lo, hi = cf.minutes.min(), cf.minutes.max()


def colour(v):
    t = (v - lo) / (hi - lo or 1)
    r, g = int(255 * t), int(200 * (1 - t))
    return f"#{r:02x}{g:02x}40"


add_parcels(m, cf.assign(colour=cf.minutes.map(colour)), colour_by="colour", fields=("khasra_no", "minutes", "road_km"),
            fill_opacity=.55, line="#ffffff", weight=.6)
add_highlight(m, roads, "#94a3b8", "Roads", fields=["name"], fill_opacity=0)
add_highlight(m, sa, "#22d3ee", f"Within {minutes:g} min", fill_opacity=0)
for g, name in zip(fac.to_crs(4326).geometry, fac.name):
    folium.Marker([g.y, g.x], tooltip=name, icon=folium.Icon(color="red" if name == target.name.iloc[0] else "gray")).add_to(m)
b = roads.to_crs(4326).total_bounds
m.fit_bounds([[b[1], b[0]], [b[3], b[2]]])
st_folium(m, height=560, use_container_width=True, returned_objects=[], key=f"{kind}{minutes}")
st.caption("Parcel colour: green = closest, red = farthest by travel time. Cyan lines: roads reachable within the time limit.")
