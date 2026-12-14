import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
import streamlit as st  # noqa: E402

import crop_monitor as cm  # noqa: E402
from gisapp.share import qp, task_actions  # noqa: E402
from gisapp.view3d import show_3d  # noqa: E402
from gisapp.common import CROP_COLOURS, DATA, PINK, add_highlight, add_parcels, base_map, page_header, parcels, show_map, status  # noqa: E402

page_header("Crop monitoring and girdawari check", "Project 05", "Rasterio, NumPy")
status("tested", "Tested: NDVI separates green crops from bare land; stale girdawari entries are flagged.")

truth = parcels("parcel_truth")


@st.cache_data
def indices():
    nd, prof = cm.ndvi(DATA / "ms_4band_1m.tif")
    vr, vprof = cm.vari(DATA / "ortho_rgb_0p5m.tif")
    with rasterio.open(DATA / "ortho_rgb_0p5m.tif") as s:
        rgb = np.moveaxis(s.read(out_shape=(3, s.height // 2, s.width // 2)), 0, -1)
    return nd, prof, vr, vprof, rgb


nd, prof, vr, vprof, rgb = indices()
a, b, c = st.columns(3)
for col, img, title, cmap in ((a, rgb, "Orthophoto (RGB)", None), (b, nd, "NDVI = (NIR − Red) / (NIR + Red)", "RdYlGn"),
                              (c, vr, "VARI = (G − R) / (G + R − B), RGB only", "RdYlGn")):
    fig, ax = plt.subplots(figsize=(4, 3.6))
    ax.imshow(img, cmap=cmap, vmin=None if cmap is None else (0 if "NDVI" in title else -.2),
              vmax=None if cmap is None else (.8 if "NDVI" in title else .4))
    ax.set_axis_off()
    col.markdown(f"**{title}**")
    col.pyplot(fig, width="stretch")
    plt.close(fig)

stats = cm.zonal_stats(nd, prof, truth).assign(crop=truth.crop.values)
st.subheader("NDVI per parcel by crop")
st.bar_chart(stats.groupby("crop").ndvi_mean.mean().sort_values(), color="#0B7A75", horizontal=True)

st.subheader("Girdawari check: does the recorded crop match the image?")
n_stale = st.slider("Simulate stale girdawari entries (bare fields recorded as sugarcane)", 0, 20, min(20, max(0, qp("stale", 5))))
thr = st.slider("NDVI threshold for 'crop visible'", .15, .5, min(.5, max(.15, qp("ndvi", .30))), .01)
recorded = truth.crop.copy()
stale = truth.index[truth.crop.isin(["ploughed", "stubble", "fallow"])][:n_stale]
recorded.loc[stale] = "sugarcane"
report = cm.girdawari_check(stats.drop(columns="crop"), recorded, threshold=thr)
k1, k2 = st.columns([1, 2])
with k1:
    st.dataframe(report.status.value_counts().rename("parcels"), width="stretch")
    st.dataframe(report[report.status != "consistent"][["khasra_no", "recorded_crop", "ndvi_mean", "status"]],
                 hide_index=True, width="stretch")
with k2:
    st.markdown("**Recorded crop on the map; pink outline = girdawari does not match the image**")
if True:
    m = base_map()
    add_parcels(m, truth.assign(colour=truth.crop.map(CROP_COLOURS)), colour_by="colour",
                fields=("khasra_no", "crop"), fill_opacity=.35)
    flagged = truth[report.status.values != "consistent"]
    add_highlight(m, flagged, PINK, "Mismatch", fields=["khasra_no", "crop"], fill_opacity=.0)
    m._gs_legend = dict(sorted(CROP_COLOURS.items()), **{"girdawari mismatch": PINK})
    m._gs_title = "Girdawari check against NDVI"
    t2, t3 = st.tabs(["🗺️ 2D map", "🌈 3D NDVI"])
    with t2:
        show_map(m, f"girdawari_{n_stale}_{round(thr * 100)}")
    with t3:
        show_3d(truth.assign(ndvi_mean=report.ndvi_mean.values, status=report.status.values), "ndvi_mean", "ndvi_mean",
                fields=("khasra_no", "crop", "ndvi_mean", "status"), title="NDVI per parcel: rainbow colour, height = greenness",
                key="ndvi3d", legend_title="Mean NDVI", max_height_m=40)
st.download_button("Download girdawari report (CSV)", report.to_csv(index=False), "girdawari_check.csv")
task_actions("Girdawari check against satellite NDVI",
             {"parcels": len(report), "consistent": int((report.status == "consistent").sum()),
              "flagged": int((report.status != "consistent").sum()), "NDVI threshold": thr},
             tables={"Flagged parcels": report[report.status != "consistent"], "All parcels": report},
             geo={"girdawari": truth.assign(status=report.status.values, ndvi_mean=report.ndvi_mean.values)},
             map_key=f"girdawari_{n_stale}_{round(thr * 100)}", params={"stale": n_stale, "ndvi": thr},
             notes="NDVI from the 1 m 4-band image, averaged per parcel; a recorded crop on a parcel below the threshold "
                   "is flagged for a field visit.")
