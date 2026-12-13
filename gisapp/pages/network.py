import folium
import streamlit as st

import access_analysis as aa
from gisapp.share import qp, task_actions
from gisapp.common import AMBER, SKY, WATER, add_highlight, add_parcels, base_map, fit_to, layer, page_header, parcels, show_map, status

page_header("Access to land-record services", "Project 07", "NetworkX, GeoPandas")
status("tested", "Tested: noded, connected road graph; fastest-route logic; closest facility for every parcel; isochrones.")

roads, fac, truth = layer("road"), layer("facility"), parcels("parcel_truth")
G = aa.build_graph(roads)
c1, c2 = st.columns(2)
kinds = sorted(fac["type"].unique())
kind = c1.selectbox("Facility", kinds, index=kinds.index(qp("facility", kinds[0])) if qp("facility", kinds[0]) in kinds else 0,
                    format_func=lambda t: fac[fac["type"] == t].name.iloc[0])
minutes = c2.slider("Service area (minutes by road)", 1.0, 10.0, min(10.0, max(1.0, qp("minutes", 5.0))), .5)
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


RAMP = [(0x3F, 0x8A, 0x3C), (0xD9, 0x9A, 0x1E), (0xC2, 0x41, 0x2D)]      # field green -> wheat gold -> brick red


def colour(v):
    t = (v - lo) / (hi - lo or 1) * (len(RAMP) - 1)
    i = min(int(t), len(RAMP) - 2)
    a, b, f = RAMP[i], RAMP[i + 1], t - i
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(a, b))


add_parcels(m, cf.assign(colour=cf.minutes.map(colour)), colour_by="colour", fields=("khasra_no", "minutes", "road_km"),
            fill_opacity=.55, line="#ffffff", weight=.6)
add_highlight(m, roads, "#F4F6F5", "Roads", fields=["name"], fill_opacity=0)
add_highlight(m, sa, "#4FA3E8", f"Within {minutes:g} min", fill_opacity=0)
for g, name in zip(fac.to_crs(4326).geometry, fac.name):
    chosen = name == target.name.iloc[0]
    folium.CircleMarker([g.y, g.x], radius=11 if chosen else 7, tooltip=name, popup=name, color="#ffffff", weight=2,
                        fill=True, fill_color=WATER if chosen else "#5B6B73", fill_opacity=1).add_to(m)
b = roads.to_crs(4326).total_bounds
fit_to(m, roads, pad=.02)
m._gs_title = f"Access to {target.name.iloc[0]}"
m._gs_legend = {f"{lo:.1f} min (closest)": colour(lo), f"{(lo + hi) / 2:.1f} min": colour((lo + hi) / 2), f"{hi:.1f} min (farthest)": colour(hi), f"roads within {minutes:g} min": "#4FA3E8", "selected facility": WATER}
mkey = f"access_{kind}_{minutes:g}".replace(".", "_")
show_map(m, mkey)
st.caption("Parcel colour: green = closest, gold = middle, red = farthest by travel time. Blue lines: roads reachable within the time limit.")
task_actions(f"Access to {target.name.iloc[0]} by road",
             {"parcels": len(cf), "median minutes": round(float(cf.minutes.median()), 1),
              "worst parcel": f"{cf.loc[cf.minutes.idxmax(), 'khasra_no']} ({cf.minutes.max():.1f} min)",
              f"road km within {minutes:g} min": round(float(sa.length.sum()) / 1000, 2)},
             tables={"Travel time per parcel": cf.sort_values("minutes", ascending=False)},
             geo={"travel_time_per_parcel": cf, "service_area": sa, "facilities": fac}, map_key=mkey,
             params={"facility": kind, "minutes": minutes},
             notes="Road graph built with NetworkX from the road layer (noded at intersections); travel time from length "
                   "and road speed; parcels connect to the nearest road node.")
