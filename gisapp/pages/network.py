import folium
import streamlit as st

import access_analysis as aa
from gisapp.common import AMBER, SKY, add_highlight, add_parcels, base_map, layer, page_header, parcels, show_map, status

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
k[0].metric("Road graph (nodes · edges)", f"{G.number_of_nodes()} · {G.number_of_edges()}")
k[1].metric("Median travel time", f"{cf.minutes.median():.1f} min")
k[2].metric("Worst parcel", f"{cf.minutes.max():.1f} min", cf.loc[cf.minutes.idxmax(), "khasra_no"], delta_color="off")
k[3].metric(f"Roads within {minutes:g} min", f"{sa.length.sum() / 1000:.2f} km")

m = base_map(16)
lo, hi = cf.minutes.min(), cf.minutes.max()


RAMP = [(0x5e, 0xea, 0xd4), (0xa7, 0x8b, 0xfa), (0xf4, 0x72, 0xb6)]      # teal -> violet -> pink


def colour(v):
    t = (v - lo) / (hi - lo or 1) * (len(RAMP) - 1)
    i = min(int(t), len(RAMP) - 2)
    a, b, f = RAMP[i], RAMP[i + 1], t - i
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(a, b))


add_parcels(m, cf.assign(colour=cf.minutes.map(colour)), colour_by="colour", fields=("khasra_no", "minutes", "road_km"),
            fill_opacity=.55, line="#ffffff", weight=.6)
add_highlight(m, roads, "#94a3b8", "Roads", fields=["name"], fill_opacity=0)
add_highlight(m, sa, SKY, f"Within {minutes:g} min", fill_opacity=0)
for g, name in zip(fac.to_crs(4326).geometry, fac.name):
    chosen = name == target.name.iloc[0]
    folium.CircleMarker([g.y, g.x], radius=11 if chosen else 7, tooltip=name, popup=name, color="#ffffff", weight=2,
                        fill=True, fill_color=AMBER if chosen else "#98a3b6", fill_opacity=1).add_to(m)
b = roads.to_crs(4326).total_bounds
m.fit_bounds([[b[1], b[0]], [b[3], b[2]]])
m._gs_legend = {f"{lo:.1f} min (closest)": colour(lo), f"{(lo + hi) / 2:.1f} min": colour((lo + hi) / 2), f"{hi:.1f} min (farthest)": colour(hi), f"roads within {minutes:g} min": SKY, "selected facility": AMBER}
show_map(m, f"access_{kind}_{minutes:g}".replace(".", "_"))
st.caption("Parcel colour: teal = closest, violet = middle, pink = farthest by travel time. Sky-blue lines: roads reachable within the time limit.")
