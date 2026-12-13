"""
PLRA GeoStack: every project of the portfolio in one Streamlit app.

    streamlit run streamlit_app.py
    docker compose up streamlit            # with PostGIS and MapServer: http://localhost:8501
"""
import streamlit as st

st.set_page_config(page_title="PLRA GeoStack · GIS developer portfolio", page_icon="🗺️", layout="wide")

P = "gisapp/pages/"
pages = {
    "Overview": [st.Page(P + "home.py", title="Home and skill matrix", default=True)],
    "Python GIS libraries": [
        st.Page(P + "qa.py", title="01 Parcel QA · GeoPandas"),
        st.Page(P + "mutation.py", title="02 Mutation engine · Shapely"),
        st.Page(P + "etl.py", title="03-04 Data ETL · GDAL, Fiona"),
        st.Page(P + "crops.py", title="05 Crop monitor · Rasterio"),
        st.Page(P + "crs.py", title="06 GNSS and CRS · PyProj"),
        st.Page(P + "network.py", title="07 Network analysis"),
        st.Page(P + "geocoder.py", title="08 Geocoding"),
    ],
    "Databases and services": [
        st.Page(P + "database.py", title="10 PostGIS LRMIS and intiqal"),
        st.Page(P + "services.py", title="13 OGC services · MapServer"),
    ],
    "Web GIS": [st.Page(P + "webmaps.py", title="16-19 Leaflet, OpenLayers, MapLibre, ArcGIS")],
    "Flagships": [st.Page(P + "flagship_qa.py", title="A Cadastral QA pipeline")],
    "More code": [st.Page(P + "more_code.py", title="09 ArcPy · 11 SQL Server · 12 Oracle · 15 .NET · DevOps")],
}
st.navigation(pages).run()
