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
.block-container{padding-top:2.2rem;padding-left:2rem;padding-right:2rem;max-width:100%}
h1{background:linear-gradient(90deg,#5eead4 0%,#38bdf8 40%,#a78bfa 75%,#f472b6 100%);-webkit-background-clip:text;
   background-clip:text;color:transparent!important;font-style:italic;letter-spacing:-.01em}
h2,h3{color:#e7ecf3}
[data-testid="stMetric"]{background:linear-gradient(160deg,#121a28,#0e1420);border:1px solid #25324a;border-radius:14px;
   padding:12px 16px;box-shadow:0 18px 40px -26px #000}
[data-testid="stMetricValue"]{color:#5eead4}
[data-testid="stMetricLabel"] p{color:#98a3b6;text-transform:uppercase;font-size:.72rem;letter-spacing:.06em}
.stButton>button[kind="primary"],.stDownloadButton>button{background:linear-gradient(90deg,#5eead4,#38bdf8);color:#04201c;
   border:0;font-weight:600}
.stButton>button:hover,.stDownloadButton>button:hover{filter:brightness(1.08);box-shadow:0 0 0 2px #a78bfa66}
[data-baseweb="tab-list"] button[aria-selected="true"]{color:#5eead4}
iframe{border-radius:14px}
[data-testid="stSidebarHeader"] img,[data-testid="stLogo"]{height:3.1rem!important;max-width:100%}
.gs-by{color:#98a3b6;font-size:.78rem;margin:-6px 0 4px}.gs-by b{color:#5eead4;font-weight:600}
.gs-brand{display:flex;gap:10px;align-items:center;margin:-8px 0 6px}
.gs-brand .mono{width:40px;height:40px;border-radius:11px;background:#0a0e17;border:1px solid #5eead4;display:grid;place-items:center;
   font:italic 22px 'Instrument Serif',Georgia,serif;color:#5eead4}
.gs-brand b{font:italic 22px 'Instrument Serif',Georgia,serif;background:linear-gradient(90deg,#5eead4,#a78bfa);
   -webkit-background-clip:text;background-clip:text;color:transparent}
.gs-brand small{display:block;color:#98a3b6;font-size:.72rem}
</style>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("""<div class="gs-by">by <b>Muhammad Safdar</b> · GIS developer portfolio</div>""", unsafe_allow_html=True)
    st.slider("Map height (px)", 500, 1300, 760, 20, key="map_height", help="Every map on every page")

P = "gisapp/pages/"
pages = {
    "Overview": [st.Page(P + "home.py", title="Home and skill matrix", icon="🏠", default=True)],
    "Python GIS libraries": [
        st.Page(P + "qa.py", title="01 Parcel QA · GeoPandas", icon="🧭"),
        st.Page(P + "mutation.py", title="02 Mutation engine · Shapely", icon="✂️"),
        st.Page(P + "etl.py", title="03-04 Data ETL · GDAL, Fiona", icon="🔄"),
        st.Page(P + "crops.py", title="05 Crop monitor · Rasterio", icon="🌾"),
        st.Page(P + "crs.py", title="06 GNSS and CRS · PyProj", icon="📡"),
        st.Page(P + "network.py", title="07 Network analysis", icon="🛣️"),
        st.Page(P + "geocoder.py", title="08 Geocoding", icon="📍"),
    ],
    "Databases and services": [
        st.Page(P + "database.py", title="10 PostGIS LRMIS and intiqal", icon="🗄️"),
        st.Page(P + "services.py", title="13 OGC services · MapServer", icon="🌐"),
    ],
    "Web GIS": [st.Page(P + "webmaps.py", title="16-19 Leaflet, OpenLayers, MapLibre, ArcGIS", icon="🗺️")],
    "Flagships": [st.Page(P + "flagship_qa.py", title="A Cadastral QA pipeline", icon="🚀")],
    "More code": [st.Page(P + "more_code.py", title="09 ArcPy · 11 SQL Server · 12 Oracle · 15 .NET · DevOps", icon="🧩")],
}
st.navigation(pages).run()

with st.sidebar:
    st.caption("Synthetic data only · not affiliated with PLRA  \n"
               "[GitHub](https://github.com/safdar404/geoplratest) · [Portfolio](https://safdar404.github.io/) · "
               "[LinkedIn](https://www.linkedin.com/in/safdar-geoai/)")
