import pandas as pd
import streamlit as st
from pyproj import Transformer

import mauza_geocoder as mg
from gisapp.share import qp, task_actions
from gisapp.common import SKY, add_highlight, add_parcels, base_map, page_header, parcels, show_map, status, table

page_header("Geocoding rural addresses", "Project 08", "RapidFuzz, GeoPandas")
status("tested", "Tested: 9 messy address patterns resolve correctly; nonsense stays unmatched; reverse geocoding by point.")

gc = mg.Geocoder(table("gazetteer.csv"))
q = st.text_input("Citizen's address text", qp("q", "Chak no. 12 tehsil raiwind, fard missing"))
r = gc.geocode(q)
if r.mauza:
    st.success(f"**{r.mauza}** · tehsil {r.tehsil} · hadbast {r.hadbast_no} · score {r.score}")
else:
    st.warning(f"Unmatched (best score {r.score}): sent to a person for review.")
st.caption(f"Normalised: `{mg.normalise(q)}`")

st.subheader("Batch: sample complaints")
rows = [gc.geocode(t).__dict__ for t in table("complaints.csv").address_text]
batch = pd.DataFrame(rows)[["query", "mauza", "tehsil", "hadbast_no", "score"]]
st.dataframe(batch, hide_index=True, width="stretch")
task_actions("Geocoding citizen addresses",
             {"your address": r.mauza or "unmatched", "score": r.score, "batch addresses": len(batch),
              "batch matched": int(batch.mauza.notna().sum())},
             tables={"Your address": pd.DataFrame([r.__dict__]), "Batch results": batch}, params={"q": q},
             notes="Rural Punjab addresses are normalised (chak / mouza / tehsil spellings, Urdu-English variants), then "
                   "fuzzy-matched to the mauza gazetteer with RapidFuzz; low scores go to a person for review.")

st.subheader("Reverse geocoding: click the map")
truth = parcels("parcel_truth")
m = base_map()
add_parcels(m, truth)
sel = st.session_state.get("rev")
if sel is not None:
    add_highlight(m, truth[truth.khasra_no == sel["khasra_no"]], SKY, "Found", fields=["khasra_no"], fill_opacity=.3)
m._gs_title = "Reverse geocoding: click a parcel"
out = show_map(m, "reverse_geocode", returned=["last_clicked"])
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
