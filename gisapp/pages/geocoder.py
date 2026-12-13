import pandas as pd
import streamlit as st
from pyproj import Transformer
from streamlit_folium import st_folium

import mauza_geocoder as mg
from gisapp.common import add_highlight, add_parcels, base_map, page_header, parcels, status, table

page_header("Geocoding rural addresses", "Project 08", "RapidFuzz, GeoPandas")
status("tested", "Tested: 9 messy address patterns resolve correctly; nonsense stays unmatched; reverse geocoding by point.")

gc = mg.Geocoder(table("gazetteer.csv"))
q = st.text_input("Citizen's address text", "Chak no. 12 tehsil raiwind, fard missing")
r = gc.geocode(q)
if r.mauza:
    st.success(f"**{r.mauza}** · tehsil {r.tehsil} · hadbast {r.hadbast_no} · score {r.score}")
else:
    st.warning(f"Unmatched (best score {r.score}): sent to a person for review.")
st.caption(f"Normalised: `{mg.normalise(q)}`")

st.subheader("Batch: sample complaints")
rows = [gc.geocode(t).__dict__ for t in table("complaints.csv").address_text]
st.dataframe(pd.DataFrame(rows)[["query", "mauza", "tehsil", "hadbast_no", "score"]], hide_index=True, width="stretch")

st.subheader("Reverse geocoding: click the map")
truth = parcels("parcel_truth")
m = base_map()
add_parcels(m, truth)
sel = st.session_state.get("rev")
if sel is not None:
    add_highlight(m, truth[truth.khasra_no == sel["khasra_no"]], "#22d3ee", "Found", fields=["khasra_no"], fill_opacity=.3)
out = st_folium(m, height=480, use_container_width=True, returned_objects=["last_clicked"], key="rev-map")
if out and out.get("last_clicked"):
    lat, lng = out["last_clicked"]["lat"], out["last_clicked"]["lng"]
    e, n = Transformer.from_crs(4326, 32643, always_xy=True).transform(lng, lat)
    hit = mg.reverse(truth, e, n)
    if hit != sel:
        st.session_state["rev"] = hit
        st.rerun()
if sel:
    st.info(f"Khasra **{sel['khasra_no']}** · khewat {sel['khewat_no']} · {sel['land_use']}")
elif out and out.get("last_clicked"):
    st.info("No parcel at that point.")
