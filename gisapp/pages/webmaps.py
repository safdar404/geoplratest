import streamlit as st

import build_standalone as bs
from gisapp.common import map_height, page_header, status

page_header("Web GIS clients", "Projects 16-19", "Leaflet, OpenLayers, MapLibre GL JS, ArcGIS Maps SDK for JavaScript")
st.markdown("The same parcels in four web map libraries. Each page is a stand-alone build with the data inlined; "
            "the libraries load from public CDNs in your browser.")


@st.cache_data
def page(project: str) -> str:
    return bs.build(project).read_text()


tabs = st.tabs(["Leaflet: citizen viewer", "OpenLayers: UTM survey", "MapLibre: crop analytics", "ArcGIS Maps SDK"])
notes = [
    ("tested", "Tested in a browser: search by khasra, popups, fard-style record panel."),
    ("tested", "Tested in a browser: native EPSG:32643 view with proj4, live UTM readout, distance and area tools."),
    ("tested", "Tested in a browser: data-driven NDVI styling, 3D extrusion by NDVI, crop filter."),
    ("untested", "Untested here: the ArcGIS CDN (js.arcgis.com) was blocked in the build sandbox. Should work in your browser."),
]
for tab, project, (kind, note) in zip(tabs, bs.PROJECTS, notes):
    with tab:
        status(kind, note)
        html = page(project)
        st.iframe(html, height=map_height() + 60)
        st.download_button("Download this page (single HTML file)", html, f"{project}.html", "text/html", key=project)
