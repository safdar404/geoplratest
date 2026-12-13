import geopandas as gpd
import pandas as pd
import streamlit as st

import mutation_engine as me
from gisapp.share import qp, task_actions
from gisapp.common import AMBER, GREEN, PINK, SKY, add_highlight, add_parcels, base_map, fit_to, kanal_marla, map_height, page_header, parcels, show_map, status

page_header("Mutation (intiqal) geometry engine", "Project 02", "Shapely 2")
status("tested", "Tested: exact-area splits (0.01 m²), merge, repair, snapping and mutation checks; 10 unit tests.")

truth = parcels("parcel_truth")
tab1, tab2 = st.tabs(["Taqseem (partition)", "Repair and snap the contractor's errors"])

with tab1:
    c1, c2 = st.columns([1, 3])
    with c1:
        opts = sorted(truth.khasra_no)
        khasra = st.selectbox("Khasra to partition", opts, index=opts.index(qp("k", "41//8")) if qp("k", "41//8") in opts else opts.index("41//8"))
        n = st.radio("Number of parts", [2, 3], horizontal=True, index=1 if qp("parts", 2) == 3 else 0)
        s2 = None
        if n == 2:
            s1 = st.slider("Part 1 share (%)", 5, 95, min(95, max(5, qp("s1", 40))))
            shares = [s1 / 100, 1 - s1 / 100]
        else:
            s1 = st.slider("Part 1 share (%)", 5, 80, min(80, max(5, qp("s1", 30))))
            s2 = st.slider("Part 2 share (%)", 5, 95 - s1, min(95 - s1, max(5, qp("s2", min(40, 95 - s1)))))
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
        fit_to(m, gpd.GeoDataFrame(geometry=[parent], crs=truth.crs), pad=.35)
        m._gs_legend = dict(zip(names, colours))
        m._gs_title = f"Taqseem of khasra {khasra}"
        mkey = f"split_{khasra.replace('/', '_')}_{n}_{round(shares[0] * 100)}"
        show_map(m, mkey)
    kids_gdf = gpd.GeoDataFrame({"khasra_no": names, "share": shares, "area_m2": [round(k.area, 2) for k in kids],
                                 "area": [kanal_marla(k.area) for k in kids]}, geometry=kids, crs=truth.crs)
    task_actions(f"Taqseem (partition) of khasra {khasra} into {n}",
                 {"parent area m²": round(parent.area, 2), "new khasras": ", ".join(names),
                  "checks passed": f"{sum(c.passed for c in checks)} of {len(checks)}",
                  "area difference m²": round(abs(sum(k.area for k in kids) - parent.area), 4)},
                 tables={"New khasras": kids_gdf.drop(columns="geometry"),
                         "Mutation checks": pd.DataFrame([{"check": c.name, "passed": c.passed, "detail": c.detail} for c in checks])},
                 geo={"new_khasras": kids_gdf, "parent": truth[truth.khasra_no == khasra]}, map_key=mkey,
                 params={"k": khasra, "parts": n, "s1": s1, "s2": s2})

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
            m._gs_title = f"{title}: {int((~data.is_valid).sum())} invalid"
            show_map(m, f"fix_{title.lower()}", height=int(map_height() * .85), downloads=False)
