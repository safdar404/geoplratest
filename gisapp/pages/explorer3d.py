import geopandas as gpd
import pandas as pd
import streamlit as st

import crop_monitor as cm
from gisapp.common import CROP_COLOURS, DATA, USE_COLOURS, layer, page_header, parcels, status, table
from gisapp.share import task_actions
from gisapp.view3d import show_3d

page_header("3D Mauza Explorer", "New", "MapLibre GL, GeoPandas, Rasterio, PostGIS-style joins")
status("tested", "Every parcel of Mauza 421 joined to its register, mutations and satellite NDVI, then raised in 3D.")


@st.cache_data
def mauza() -> gpd.GeoDataFrame:
    p = parcels("parcel_truth").copy()
    nd, prof = cm.ndvi(DATA / "ms_4band_1m.tif")
    p["ndvi_mean"] = cm.zonal_stats(nd, prof, p).ndvi_mean.values
    p["area_m2"] = p.area.round(1)
    p["area_kanal"] = (p.area_m2 / 505.857).round(2)
    owners = table("khewat_owner.csv").groupby("khewat_no").owner_id.nunique().rename("owners")
    muts = table("mutation_history.csv").groupby("khewat_no").size().rename("mutations")
    p = p.join(owners, on="khewat_no").join(muts, on="khewat_no").fillna({"owners": 0, "mutations": 0})
    roads = layer("road").to_crs(p.crs).union_all()
    p["road_distance_m"] = p.geometry.centroid.distance(roads).round(1)
    p["murabba"] = p.murabba.astype(str)
    return p


p = mauza()
NUM = {"ndvi_mean": "NDVI (satellite greenness)", "area_m2": "Parcel area (m²)", "owners": "Owners on the khewat",
       "mutations": "Mutations on the khewat", "road_distance_m": "Distance to road (m)"}
CAT = {"land_use": "Land use", "crop": "Crop", "murabba": "Murabba", "khewat_no": "Khewat"}
label = {**NUM, **CAT}

c1, c2, c3, c4 = st.columns(4)
colour = c1.selectbox("Colour by (rainbow)", list(label), index=0, format_func=label.get)
height = c2.selectbox("Height by", ["none", *NUM], index=1, format_func=lambda k: "Flat" if k == "none" else NUM[k])
uses = c3.multiselect("Land use", sorted(p.land_use.unique()), default=sorted(p.land_use.unique()))
mur = c4.multiselect("Murabba", sorted(p.murabba.unique()), default=sorted(p.murabba.unique()))
lo, hi = st.slider("NDVI range", -0.2, 1.0, (-0.2, 1.0), .01)

f = p[p.land_use.isin(uses) & p.murabba.isin(mur) & p.ndvi_mean.between(lo, hi)]
k = st.columns(5)
k[0].metric("Parcels shown", len(f), help=f"of {len(p)} in the mauza")
k[1].metric("Area (acres)", f"{f.area_m2.sum() / 4046.86:.0f}")
k[2].metric("Mean NDVI", f"{f.ndvi_mean.mean():.2f}" if len(f) else "–")
k[3].metric("Khewats", f.khewat_no.nunique())
k[4].metric("Mutations", int(f.drop_duplicates("khewat_no").mutations.sum()))

if f.empty:
    st.warning("No parcel matches these filters.")
    st.stop()
palette = {"land_use": USE_COLOURS, "crop": CROP_COLOURS}.get(colour) if st.toggle("Survey colours for land use and crop",
                                                                                   False) else None
data = f.assign(khewat_no=f.khewat_no.astype(str)) if colour == "khewat_no" else f
show_3d(data, colour, None if height == "none" else height,
        fields=("khasra_no", "land_use", "crop", "area_kanal", "ndvi_mean", "khewat_no", "owners", "mutations", "road_distance_m"),
        title=f"{label[colour]}" + ("" if height == "none" else f" · height = {NUM[height].split(' (')[0].lower()}"),
        key="explorer", palette=palette, lines=layer("road"), legend_title=label[colour])
st.caption("Drag to pan, right-drag (or Ctrl + drag) to tilt and rotate. Hover a parcel for its record; "
           "type a khasra number such as 41//8 and press Find to fly to it.")

left, right = st.columns([2, 3])
with left:
    st.subheader(f"{label[colour]} summary")
    if colour in NUM:
        st.dataframe(f[colour].describe().round(3).rename(label[colour]), width="stretch")
    else:
        st.bar_chart(f[colour].astype(str).value_counts(), color="#3949AB", horizontal=True)
with right:
    st.subheader("Parcel table")
    cols = ["khasra_no", "land_use", "crop", "area_kanal", "ndvi_mean", "khewat_no", "owners", "mutations", "road_distance_m"]
    st.dataframe(f[cols].sort_values(colour), hide_index=True, width="stretch", height=320)
st.download_button("Download the filtered parcels (GeoJSON)", f.to_crs(4326).to_json(), "mauza_421_explorer.geojson",
                   "application/geo+json")
task_actions("3D Mauza Explorer", {"parcels shown": len(f), "colour": label[colour],
                                   "height": "flat" if height == "none" else NUM[height]},
             tables={"Parcels": f.drop(columns="geometry")}, geo={"parcels": f},
             notes="Parcels joined to the khewat register, mutation history, NDVI and the road network.")
