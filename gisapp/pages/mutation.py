import geopandas as gpd
import pandas as pd
import streamlit as st

import mutation_engine as me
from gisapp.common import AMBER, GREEN, PINK, SKY, add_highlight, add_parcels, base_map, kanal_marla, map_height, page_header, parcels, show_map, status

page_header("Mutation (intiqal) geometry engine", "Project 02", "Shapely 2")
status("tested", "Tested: exact-area splits (0.01 m²), merge, repair, snapping and mutation checks; 10 unit tests.")

truth = parcels("parcel_truth")
tab1, tab2 = st.tabs(["Taqseem (partition)", "Repair and snap the contractor's errors"])

with tab1:
    c1, c2 = st.columns([1, 3])
    with c1:
        khasra = st.selectbox("Khasra to partition", sorted(truth.khasra_no), index=sorted(truth.khasra_no).index("41//8"))
        n = st.radio("Number of parts", [2, 3], horizontal=True)
        if n == 2:
            s1 = st.slider("Part 1 share (%)", 5, 95, 40)
            shares = [s1 / 100, 1 - s1 / 100]
        else:
            s1 = st.slider("Part 1 share (%)", 5, 80, 30)
            s2 = st.slider("Part 2 share (%)", 5, 95 - s1, min(40, 95 - s1))
            shares = [s1 / 100, s2 / 100, 1 - (s1 + s2) / 100]
    parent = truth[truth.khasra_no == khasra].geometry.iloc[0]
    neighbours = [g for k, g in zip(truth.khasra_no, truth.geometry) if k != khasra and g.distance(parent) < 1]
    kids = me.split_by_area(parent, shares)
    names = me.next_khasra_numbers(khasra, truth.khasra_no.tolist(), n)
    checks = me.mutation_checks(parent, kids, neighbours)
    with c1:
        st.dataframe(pd.DataFrame({"new khasra": names, "share": [f"{s:.0%}" for s in shares],
                                   "area m²": [round(k.area, 2) for k in kids], "area": [kanal_marla(k.area) for k in kids]}),
                     hide_index=True, width="stretch")
        for c in checks:
            (st.success if c.passed else st.error)(f"{c.name} {c.detail}")
    with c2:
        m = base_map()
        add_parcels(m, truth)
        colours = [GREEN, SKY, PINK]
        for k, name, col in zip(kids, names, colours):
            add_highlight(m, gpd.GeoDataFrame({"khasra": [name], "area_m2": [round(k.area, 1)]}, geometry=[k], crs=truth.crs),
                          col, name, fields=["khasra", "area_m2"], fill_opacity=.45)
        b = gpd.GeoSeries([parent], crs=truth.crs).to_crs(4326).total_bounds
        m.fit_bounds([[b[1], b[0]], [b[3], b[2]]], padding=(60, 60))
        m._gs_legend = dict(zip(names, colours))
        show_map(m, f"split_{khasra.replace('/', '_')}_{n}_{round(shares[0] * 100)}")

with tab2:
    delivered = parcels("parcel")
    bad = delivered[~delivered.is_valid]
    fixed = delivered.copy()
    log = []
    for i in bad.index:
        fixed.at[i, "geometry"] = me.repair(fixed.at[i, "geometry"])
        log.append(("repair", fixed.at[i, "khasra_no"], "bow-tie ring rebuilt as its hull"))
    for k in ("41//14", "42//14"):
        i = fixed.index[fixed.khasra_no == k][0]
        nb = [g for j, g in fixed.geometry.items() if j != i and g.distance(fixed.at[i, "geometry"]) < 6]
        before = fixed.at[i, "geometry"]
        fixed.at[i, "geometry"] = me.snap_to_neighbours(before, nb, 5.0)
        log.append(("snap", k, f"{before.symmetric_difference(fixed.at[i, 'geometry']).area:.0f} m² moved back onto neighbours"))
    st.dataframe(pd.DataFrame(log, columns=["fix", "khasra", "detail"]), hide_index=True, width="stretch")
    a, b = st.columns(2)
    for col, data, title in ((a, delivered, "Before"), (b, fixed, "After")):
        with col:
            st.markdown(f"**{title}**: {int((~data.is_valid).sum())} invalid parcels")
            m = base_map()
            add_parcels(m, data)
            changed = data[data.khasra_no.isin(["41//14", "42//14", "51//19"])]
            add_highlight(m, changed, PINK if title == "Before" else GREEN, "Changed", fields=["khasra_no"], fill_opacity=.3)
            show_map(m, f"fix_{title.lower()}", height=int(map_height() * .85), downloads=False)
