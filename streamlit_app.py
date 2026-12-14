"""
Test-GeoStack: every project of the portfolio in one Streamlit app.

    streamlit run streamlit_app.py
    docker compose up streamlit            # with PostGIS and MapServer: http://localhost:8501
"""
import streamlit as st

import gisapp.common  # noqa: F401  puts every project folder on the import path before any page runs

ASSETS = "gisapp/assets/"
st.set_page_config(page_title="Test-GeoStack · Muhammad Safdar", page_icon=ASSETS + "icon.png", layout="wide",
                   initial_sidebar_state="expanded")
st.logo(ASSETS + "logo.svg", icon_image=ASSETS + "icon.svg", size="large", link="https://github.com/safdar404/geoplratest")

# Signature look: navy surfaces, teal -> sky -> violet -> pink gradient, Instrument Serif headings
st.markdown("""<style>
:root{--ink:#12263A;--paper:#F4F6F5;--line:#DCE3E0;--muted:#5B6B73;--canal:#0B7A75;--field:#3F8A3C;--wheat:#D99A1E;
      --brick:#C2412D;--water:#2B6CB0}
.block-container{padding-top:3.6rem;padding-left:2.2rem;padding-right:2.2rem;max-width:100%}
h1,h2,h3,h4{color:var(--ink);letter-spacing:-.01em}
[data-testid="stCaptionContainer"]{color:var(--muted)}
/* page header */
.gs-head{margin:.2rem 0 1rem;padding-bottom:1rem;border-bottom:1px solid var(--line)}
.gs-head h1{font-size:2rem;font-weight:700;margin:.45rem 0 .15rem;padding:0;line-height:1.2}
.gs-head p{color:var(--muted);margin:0;font-size:.92rem}
.gs-chips{display:flex;flex-wrap:wrap;gap:6px}
.gs-code{background:var(--ink);color:#fff;border-radius:5px;padding:2px 9px;font-size:.78rem;font-weight:600}
.gs-tool{background:#fff;border:1px solid var(--line);color:var(--ink);border-radius:5px;padding:2px 9px;font-size:.78rem;font-weight:500}
/* status callout */
.gs-status{display:flex;gap:12px;align-items:baseline;border:1px solid var(--line);border-left:4px solid;border-radius:6px;
  padding:9px 14px;margin:0 0 1rem;font-size:.92rem;color:var(--ink)}
.gs-status b{white-space:nowrap;font-weight:700}
/* home hero: the live globe is an iframe (gisapp/hero.py); its headline is kept here for screen readers */
.gs-hero-sr{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
/* metrics */
[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:8px;padding:12px 16px}
[data-testid="stMetricLabel"] p{color:var(--muted);font-size:.85rem;font-weight:500}
[data-testid="stMetricValue"]{color:var(--ink);font-weight:650;font-variant-numeric:tabular-nums}
/* containers, tabs, tables */
[data-testid="stVerticalBlockBorderWrapper"]{background:#fff}
[data-baseweb="tab-list"]{gap:4px;border-bottom:1px solid var(--line)}
[data-baseweb="tab-list"] button[aria-selected="true"] p{color:var(--canal);font-weight:650}
iframe{border-radius:8px}
.gs-sum{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:.85rem;color:var(--muted);padding-top:4px}
.gs-sum span b{color:var(--ink);margin-left:6px;font-weight:650;font-variant-numeric:tabular-nums}
/* sidebar */
section[data-testid="stSidebar"] [data-testid="stSidebarNavItems"] a[aria-current="page"]{background:#1F3D5C;box-shadow:inset 3px 0 0 #5FC2BC}
section[data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"]{border-color:#24405E}
[data-testid="stSidebarHeader"] img,[data-testid="stLogo"]{height:3rem!important;max-width:100%}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#A9BCC6!important}
.gs-by{color:#A9BCC6;font-size:.8rem;margin:-4px 0 6px}.gs-by b{color:#fff;font-weight:600}
/* ---- Rainbow theme: red → orange → yellow → green → blue → indigo → violet, with 3D depth ---- */
:root{--r1:#E53935;--r2:#FB8C00;--r3:#FDD835;--r4:#43A047;--r5:#1E88E5;--r6:#3949AB;--r7:#8E24AA;
  --rainbow:linear-gradient(90deg,#E53935,#FB8C00,#FDD835,#43A047,#1E88E5,#3949AB,#8E24AA)}
[data-testid="stHeader"]{background:transparent}
[data-testid="stHeader"]:before{content:"";position:absolute;left:0;right:0;top:0;height:4px;background:var(--rainbow)}
.gs-head{border-bottom:0;position:relative;padding-bottom:1.1rem}
.gs-head:after{content:"";position:absolute;left:0;right:0;bottom:0;height:4px;border-radius:4px;background:var(--rainbow)}
.gs-head h1{background:linear-gradient(90deg,#12263A 0%,#12263A 55%,#3949AB 80%,#8E24AA);-webkit-background-clip:text;
  background-clip:text;color:transparent}
.gs-code{background:var(--rainbow);text-shadow:0 1px 1px rgba(0,0,0,.35);box-shadow:0 2px 0 rgba(0,0,0,.2)}
.gs-chips .gs-tool:nth-child(7n+2){border-color:var(--r1)}.gs-chips .gs-tool:nth-child(7n+3){border-color:var(--r2)}
.gs-chips .gs-tool:nth-child(7n+4){border-color:var(--r3)}.gs-chips .gs-tool:nth-child(7n+5){border-color:var(--r4)}
.gs-chips .gs-tool:nth-child(7n+6){border-color:var(--r5)}.gs-chips .gs-tool:nth-child(7n+7){border-color:var(--r6)}
.gs-chips .gs-tool:nth-child(7n+8){border-color:var(--r7)}
/* 3D metric tiles, each a colour of the rainbow */
[data-testid="stMetric"]{border:0;border-top:4px solid var(--r5);border-radius:12px;
  box-shadow:0 1px 0 rgba(18,38,58,.06),0 8px 18px -6px rgba(18,38,58,.25);transform:perspective(600px) rotateX(0);
  transition:transform .25s,box-shadow .25s}
[data-testid="stMetric"]:hover{transform:perspective(600px) rotateX(6deg) translateY(-3px);
  box-shadow:0 16px 28px -10px rgba(18,38,58,.4)}
[data-testid="stColumn"]:nth-child(7n+1) [data-testid="stMetric"]{border-top-color:var(--r1)}
[data-testid="stColumn"]:nth-child(7n+2) [data-testid="stMetric"]{border-top-color:var(--r2)}
[data-testid="stColumn"]:nth-child(7n+3) [data-testid="stMetric"]{border-top-color:var(--r3)}
[data-testid="stColumn"]:nth-child(7n+4) [data-testid="stMetric"]{border-top-color:var(--r4)}
[data-testid="stColumn"]:nth-child(7n+5) [data-testid="stMetric"]{border-top-color:var(--r5)}
[data-testid="stColumn"]:nth-child(7n+6) [data-testid="stMetric"]{border-top-color:var(--r6)}
[data-testid="stColumn"]:nth-child(7n+7) [data-testid="stMetric"]{border-top-color:var(--r7)}
/* raised buttons */
.stButton button,.stDownloadButton button{border:0;color:#fff;background:linear-gradient(180deg,#3F51B5,#3949AB);font-weight:600;
  border-radius:8px;box-shadow:0 3px 0 #283593,0 6px 12px -4px rgba(57,73,171,.5);transition:transform .1s,box-shadow .1s}
.stButton button:hover,.stDownloadButton button:hover{color:#fff;border:0;filter:brightness(1.08)}
.stButton button:active,.stDownloadButton button:active{transform:translateY(2px);box-shadow:0 1px 0 #283593}
.stDownloadButton button{background:linear-gradient(180deg,#4CAF50,#43A047);box-shadow:0 3px 0 #2E7D32,0 6px 12px -4px rgba(67,160,71,.5)}
/* tabs, sliders, maps */
[data-baseweb="tab-highlight"]{background:var(--rainbow)!important;height:3px}
[data-testid="stSlider"] [role="slider"]{background:var(--r6);box-shadow:0 0 0 4px rgba(57,73,171,.18)}
iframe{box-shadow:0 10px 26px -12px rgba(18,38,58,.45)}
[data-testid="stDataFrame"]{border-radius:10px;box-shadow:0 6px 16px -10px rgba(18,38,58,.35)}
/* sidebar: rainbow edge, active item glow */
section[data-testid="stSidebar"]{box-shadow:inset -4px 0 0 0 transparent}
section[data-testid="stSidebar"]:after{content:"";position:absolute;top:0;right:0;bottom:0;width:4px;
  background:linear-gradient(180deg,#E53935,#FB8C00,#FDD835,#43A047,#1E88E5,#3949AB,#8E24AA)}
section[data-testid="stSidebar"] [data-testid="stSidebarNavItems"] a[aria-current="page"]{
  background:linear-gradient(90deg,rgba(229,57,53,.28),rgba(30,136,229,.22),rgba(142,36,170,.28));box-shadow:inset 3px 0 0 #FDD835}
</style>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("""<div class="gs-by">GIS developer portfolio of <b>Muhammad Safdar</b></div>""", unsafe_allow_html=True)
    st.slider("Map height (px)", 500, 1300, 760, 20, key="map_height", help="Every map on every page")

P = "gisapp/pages/"
pages = {
    "Overview": [st.Page(P + "home.py", title="Home and skill matrix", icon="🏠", default=True),
                 st.Page(P + "explorer3d.py", title="3D Mauza Explorer", icon="🌈"),
                 st.Page(P + "counter.py", title="Arazi counter: fard and intiqal (demo)", icon="🏛️")],
    "Python GIS libraries": [
        st.Page(P + "qa.py", title="01 Parcel QA (GeoPandas)", icon="🧭"),
        st.Page(P + "mutation.py", title="02 Mutation engine (Shapely)", icon="✂️"),
        st.Page(P + "etl.py", title="03-04 Data ETL (GDAL, Fiona)", icon="🔄"),
        st.Page(P + "crops.py", title="05 Crop monitoring (Rasterio)", icon="🌾"),
        st.Page(P + "crs.py", title="06 GNSS and CRS (PyProj)", icon="📡"),
        st.Page(P + "network.py", title="07 Network analysis", icon="🛣️"),
        st.Page(P + "geocoder.py", title="08 Geocoding", icon="📍"),
    ],
    "Databases and services": [
        st.Page(P + "database.py", title="10 PostGIS LRMIS and intiqal", icon="🗄️"),
        st.Page(P + "services.py", title="13 OGC services (MapServer)", icon="🌐"),
    ],
    "Web GIS": [st.Page(P + "webmaps.py", title="16-19 Leaflet, OpenLayers, MapLibre, ArcGIS", icon="🗺️")],
    "Flagships": [st.Page(P + "flagship_qa.py", title="Cadastral QA pipeline", icon="🚀")],
    "More code": [st.Page(P + "more_code.py", title="ArcPy, SQL Server, Oracle, .NET, DevOps", icon="🧩")],
}
st.navigation(pages, expanded=True).run()

with st.sidebar:
    st.caption("Synthetic data only, not affiliated with PLRA  \n"
               "[GitHub](https://github.com/safdar404/geoplratest) · [Portfolio](https://safdar404.github.io/) · "
               "[LinkedIn](https://www.linkedin.com/in/safdar-geoai/)")
