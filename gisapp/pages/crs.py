import numpy as np
import pandas as pd
import streamlit as st

import gnss_transform as gt
from gisapp.common import DATA, page_header, parcels, status
from gisapp.share import qp, task_actions

page_header("GNSS survey and coordinate systems", "Project 06", "PyProj")
status("tested", "Tested: RTK corners land within 10 cm of the map; UTM vs geodesic area under 0.2%; Web Mercator inflation shown.")

t1, t2, t3, t4 = st.tabs(["Point converter", "RTK survey accuracy", "Projection distortion", "Legacy datum"])
with t1:
    c1, c2 = st.columns(2)
    lat = c1.number_input("Latitude", 23.0, 37.0, min(37.0, max(23.0, qp("lat", 31.5204))), format="%.6f")
    lon = c2.number_input("Longitude", 60.0, 78.0, min(78.0, max(60.0, qp("lon", 74.3587))), format="%.6f")
    epsg = gt.utm_zone_for(lon, lat)
    e, n = gt.Transformer.from_crs(4326, epsg, always_xy=True).transform(lon, lat)
    st.metric(f"WGS 84 / UTM zone {epsg - 32600}N (EPSG:{epsg})", f"E {e:,.2f}  N {n:,.2f}")
    st.caption("Punjab spans two zones: 42N west of 72° E (D.G. Khan, Rajanpur), 43N east (Lahore, Bahawalnagar, Vehari).")

with t2:
    up = st.file_uploader("GNSS CSV with lat, lon columns (or use the demo survey)", type="csv")
    df = pd.read_csv(up) if up else pd.read_csv(DATA / "gnss_corners.csv")
    utm = gt.gnss_to_utm(df)
    truth = parcels("parcel_truth")
    verts = np.array([c for g in truth.geometry for c in g.exterior.coords])
    res = gt.survey_residuals(utm, verts)
    a, b, c = st.columns(3)
    a.metric("Points", len(res))
    b.metric("Mean residual", f"{res.residual_m.mean() * 100:.1f} cm")
    c.metric("Max residual", f"{res.residual_m.max() * 100:.1f} cm")
    st.dataframe(res, hide_index=True, width="stretch")
    task_actions("RTK survey accuracy check",
                 {"points": len(res), "mean residual cm": round(float(res.residual_m.mean()) * 100, 1),
                  "max residual cm": round(float(res.residual_m.max()) * 100, 1), "your point UTM": f"E {e:,.2f} N {n:,.2f}"},
                 tables={"Residuals per corner": res}, params={"lat": lat, "lon": lon},
                 notes="GNSS corners (WGS 84) transformed to UTM 43N with PyProj and compared with the nearest parcel vertex.")

with t3:
    lat3 = st.slider("Latitude", 24.0, 34.0, 31.52, .01)
    rows = [gt.distortion(code, 74.0, lat3) for code in (32643, 3857)]
    st.dataframe(pd.DataFrame(rows).assign(name=["WGS 84 / UTM 43N", "Web Mercator"]), hide_index=True, width="stretch")
    st.warning(f"At latitude {lat3:.2f}° Web Mercator inflates areas by {(rows[1]['areal_scale'] - 1) * 100:.0f}%: "
               "never measure parcel areas in EPSG:3857.")
    g = truth = parcels("parcel_truth")
    one = truth.iloc[[10]]
    st.markdown(f"Khasra {one.khasra_no.iloc[0]}: UTM area **{one.area.iloc[0]:.1f} m²**, geodesic "
                f"**{gt.geodesic_area(one.to_crs(4326).geometry.iloc[0]):.1f} m²**, Web Mercator "
                f"**{one.to_crs(3857).area.iloc[0]:.1f} m²**")

with t4:
    c1, c2 = st.columns(2)
    x = c1.number_input("Easting (Kalianpur 1962 / UTM 43N)", value=431500.0)
    y = c2.number_input("Northing", value=3492700.0)
    lon4, lat4, desc, acc = gt.legacy_to_wgs84(x, y)
    lon5, lat5 = gt.Transformer.from_crs(32643, 4326, always_xy=True).transform(x, y)
    _, _, d = gt.GEOD.inv(lon4, lat4, lon5, lat5)
    st.metric("WGS 84", f"{lat4:.6f}, {lon4:.6f}")
    st.error(f"Treating these Everest-datum coordinates as WGS 84 would misplace them by {d:.0f} m.")
    st.caption(f"Operation chosen by PROJ: {desc}")
