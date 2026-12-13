"""Shared helpers for the Streamlit app: paths, cached data, folium maps, formatting."""
from __future__ import annotations

import base64
import json
import os
import shutil
import sys
from pathlib import Path

import folium
import geopandas as gpd
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "mauza_421"
WEB = DATA / "web"
PROJECTS = ROOT / "projects"
for p in sorted(PROJECTS.iterdir()):
    if p.is_dir() and str(p) not in sys.path:
        sys.path.insert(0, str(p))
for p in (ROOT / "flagships" / "cadastral_qa_pipeline", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

KANAL = 505.857
MARLA = KANAL / 20
ACRE = 4046.86
# Muhammad Safdar's signature palette (portfolio: safdar404.github.io)
BG, SURFACE, SURFACE2 = "#0a0e17", "#121a28", "#172133"
TEAL, SKY, VIOLET, PINK, AMBER, ROSE, GREEN = "#5eead4", "#38bdf8", "#a78bfa", "#f472b6", "#fbbf24", "#fb7185", "#34d399"
PALETTE = [TEAL, SKY, VIOLET, PINK, AMBER, GREEN, ROSE, "#22d3ee"]
USE_COLOURS = {"cultivated": GREEN, "orchard": VIOLET, "abadi": AMBER, "banjar": PINK}
CROP_COLOURS = {"wheat": "#84cc16", "young_wheat": "#d9f99d", "mustard": "#facc15", "sugarcane": "#14b8a6",
                "berseem": "#22d3ee", "orchard": "#10b981", "stubble": "#fdba74", "ploughed": "#f97316",
                "fallow": "#fde68a", "built_up": "#fb7185"}


def kanal_marla(m2: float) -> str:
    t = round(m2 / MARLA)
    return f"{t // 20} kanal {t % 20} marla"


@st.cache_data
def parcels(layer: str = "parcel") -> gpd.GeoDataFrame:
    return gpd.read_file(DATA / "parcels.gpkg", layer=layer)


@st.cache_data
def layer(name: str) -> gpd.GeoDataFrame:
    return gpd.read_file(DATA / "parcels.gpkg", layer=name)


@st.cache_data
def table(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / name)


@st.cache_data
def ortho_overlay() -> tuple[str, list]:
    b = json.loads((WEB / "ortho_3857.json").read_text())
    uri = "data:image/jpeg;base64," + base64.b64encode((WEB / "ortho_3857.jpg").read_bytes()).decode()
    return uri, [[b["south"], b["west"]], [b["north"], b["east"]]]


def _inject(m: folium.Map, css: str = "", legend_html: str = "") -> None:
    """Add CSS and an optional legend from inside the map script (streamlit-folium renders only the script)."""
    from branca.element import MacroElement
    from jinja2 import Template
    el = MacroElement()
    el._template = Template("""{% macro script(this, kwargs) %}
      (function(){var s=document.createElement('style');s.textContent=""" + json.dumps(css) + """;document.head.appendChild(s);
       var html=""" + json.dumps(legend_html) + """;
       if(html){var c=L.control({position:'bottomright'});c.onAdd=function(){var d=L.DomUtil.create('div','gs-legend');
         d.innerHTML=html;L.DomEvent.disableClickPropagation(d);return d};c.addTo({{ this._parent.get_name() }});}})();
    {% endmacro %}""")
    m.add_child(el)


BASEMAPS = {   # name: (tile url, attribution, max native zoom)
    "Satellite (Esri World Imagery)": ("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                                       "Imagery © Esri, Maxar, Earthstar Geographics, GIS User Community", 19),
    "Dark (CARTO)": ("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", "© OpenStreetMap contributors © CARTO", 20),
    "Streets (OpenStreetMap)": ("https://tile.openstreetmap.org/{z}/{x}/{y}.png", "© OpenStreetMap contributors", 19),
    "Topographic (Esri)": ("https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
                           "Tiles © Esri", 19),
    "Light (CARTO)": ("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", "© OpenStreetMap contributors © CARTO", 20),
}
LABELS = ("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
          "Labels © Esri")


def base_map(height_zoom: int = 17, imagery: bool = True) -> folium.Map:
    """Folium (Leaflet) map: switchable basemaps (satellite first) plus the 0.5 m demo orthophoto as an overlay.
    Controls (layers, search, measure, draw, fullscreen, coordinates, minimap) are added by show_map()."""
    uri, bounds = ortho_overlay()
    centre = [(bounds[0][0] + bounds[1][0]) / 2, (bounds[0][1] + bounds[1][1]) / 2]
    m = folium.Map(location=centre, zoom_start=height_zoom, tiles=None, max_zoom=22, control_scale=True)
    for i, (name, (url, attr, nz)) in enumerate(BASEMAPS.items()):
        folium.TileLayer(url, attr=attr, name=name, max_native_zoom=nz, max_zoom=22, overlay=False, show=i == 0,
                         subdomains="abcd" if "{s}" in url else "abc").add_to(m)
    folium.TileLayer(LABELS[0], attr=LABELS[1], name="Place names (Esri)", overlay=True, show=False, max_native_zoom=19,
                     max_zoom=22).add_to(m)
    if imagery:
        folium.raster_layers.ImageOverlay(image=uri, bounds=bounds, name="Demo orthophoto 0.5 m (synthetic)",
                                          show=True).add_to(m)
    _inject(m, f"""
      .leaflet-container{{background:{BG};font-family:Inter,system-ui,sans-serif}}
      .leaflet-control-layers,.leaflet-control-scale-line,.leaflet-control-mouseposition,.leaflet-control-search .search-input{{
        background:{SURFACE}!important;color:#e7ecf3!important;border-color:rgba(148,163,184,.3)!important}}
      .leaflet-bar a{{background-color:#e7ecf3!important}}
      .leaflet-bar a:hover{{background-color:{TEAL}!important}}
      .leaflet-control-zoom a{{color:{BG}!important;font-weight:700}}
      .leaflet-control-layers{{border-radius:12px!important;box-shadow:0 10px 30px -12px #000}}
      .leaflet-control-layers-base label:first-child,.leaflet-control-layers label{{font-size:12.5px}}
      .leaflet-tooltip{{background:{SURFACE};color:#e7ecf3;border:1px solid {TEAL};border-radius:8px}}
      .gs-legend{{background:{SURFACE}e6;color:#e7ecf3;
        padding:8px 12px;border-radius:12px;border:1px solid rgba(148,163,184,.25);font:12px Inter,system-ui,sans-serif}}
      .gs-legend i{{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-2px}}
    """)
    m.fit_bounds(bounds)
    m._gs_bounds = bounds
    return m


def add_parcels(m: folium.Map, gdf: gpd.GeoDataFrame, colour_by: str | None = None, name: str = "Parcels",
                fields=("khasra_no", "khewat_no", "land_use"), weight: float = 1.2, fill_opacity: float = .25,
                palette: dict | None = None, line: str = TEAL) -> None:
    g = gdf.to_crs(4326).copy()
    for c in g.columns:
        if c != "geometry" and not pd.api.types.is_numeric_dtype(g[c]):
            g[c] = g[c].astype(str)
    palette = palette or USE_COLOURS

    def style(f):
        v = f["properties"].get(colour_by) if colour_by else None
        return {"color": line, "weight": weight, "fillColor": palette.get(v, v if isinstance(v, str) and v.startswith("#") else "#888888"),
                "fillOpacity": fill_opacity if colour_by else 0.02}

    gj = folium.GeoJson(g, name=name, style_function=style,
                        highlight_function=lambda f: {"weight": 4, "color": SKY, "fillOpacity": .45},
                        tooltip=folium.GeoJsonTooltip(fields=[f for f in fields if f in g.columns]),
                        popup=folium.GeoJsonPopup(fields=[f for f in fields if f in g.columns]))
    gj.add_to(m)
    if "khasra_no" in g.columns and not hasattr(m, "_gs_search"):
        m._gs_search = gj
    if colour_by and colour_by != "colour" and not hasattr(m, "_gs_legend"):
        m._gs_legend = {str(v): palette.get(v, "#888888") for v in sorted(g[colour_by].dropna().unique())}
    m._gs_geojson = g


def add_highlight(m: folium.Map, gdf: gpd.GeoDataFrame, colour: str = PINK, name: str = "Highlight",
                  fields=None, fill_opacity: float = .55) -> None:
    if gdf.empty:
        return
    g = gdf.to_crs(4326).copy()
    for c in g.columns:
        if c != "geometry" and not pd.api.types.is_numeric_dtype(g[c]):
            g[c] = g[c].astype(str)
    kw = {"tooltip": folium.GeoJsonTooltip(fields=fields)} if fields else {}
    folium.GeoJson(g, name=name, style_function=lambda f: {"color": colour, "weight": 3, "fillColor": colour,
                                                         "fillOpacity": fill_opacity}, **kw).add_to(m)


def add_legend(m: folium.Map, items: dict, title: str = "") -> None:
    m._gs_legend = items
    m._gs_legend_title = title


def map_height() -> int:
    return int(st.session_state.get("map_height", 760))


def show_map(m: folium.Map, key: str = "map", returned: list | None = None, height: int | None = None,
             downloads: bool = True):
    """Add the map tools, render full width, and offer downloads. Returns st_folium's output."""
    from folium import plugins
    from streamlit_folium import st_folium
    if getattr(m, "_gs_search", None) is not None:
        plugins.Search(layer=m._gs_search, search_label="khasra_no", placeholder="Find khasra, e.g. 41//8",
                       collapsed=False, position="topleft", search_zoom=19).add_to(m)
    plugins.Fullscreen(position="topleft", title="Full screen", title_cancel="Exit full screen").add_to(m)
    plugins.MeasureControl(position="topleft", primary_length_unit="meters", secondary_length_unit="feet",
                           primary_area_unit="sqmeters", secondary_area_unit="acres",
                           active_color=AMBER, completed_color=TEAL).add_to(m)
    plugins.Draw(export=False, position="topleft",
                 draw_options={"polyline": {"shapeOptions": {"color": AMBER}}, "polygon": {"shapeOptions": {"color": AMBER}},
                               "rectangle": {"shapeOptions": {"color": AMBER}}, "circle": False, "circlemarker": False}).add_to(m)
    plugins.LocateControl(position="topleft", strings={"title": "Show my location"}).add_to(m)
    plugins.MousePosition(position="bottomleft", separator=" · ", num_digits=6, prefix="Lat, Lon:").add_to(m)
    plugins.MiniMap(tile_layer=folium.TileLayer(BASEMAPS["Satellite (Esri World Imagery)"][0], attr="Esri"),
                    position="bottomright", toggle_display=True, zoom_level_offset=-5, width=150, height=120).add_to(m)
    folium.LayerControl(position="topright", collapsed=False).add_to(m)
    if getattr(m, "_gs_legend", None):
        rows = "".join(f"<div><i style='background:{c}'></i>{k}</div>" for k, c in m._gs_legend.items())
        title = getattr(m, "_gs_legend_title", "")
        _inject(m, legend_html=f"{'<b>' + title + '</b><br>' if title else ''}{rows}")
    out = st_folium(m, height=height or map_height(), use_container_width=True, key=key,
                    returned_objects=(returned or []) + ["all_drawings"])
    if downloads:
        c1, c2, c3, c4 = st.columns([1, 1, 1, 3])
        drawn = (out or {}).get("all_drawings") or []
        c3.download_button(f"⬇ Drawings ({len(drawn)})", json.dumps({"type": "FeatureCollection", "features": drawn}),
                           f"{key}_drawings.geojson", "application/geo+json", key=f"{key}-draw", disabled=not drawn,
                           help="Draw on the map with the pencil tools, then download as GeoJSON")
        c1.download_button("⬇ HTML map", m.get_root().render(), f"{key}.html", "text/html", key=f"{key}-html",
                           help="The whole interactive map as one file: open it in any browser")
        g = getattr(m, "_gs_geojson", None)
        if g is not None:
            c2.download_button("⬇ GeoJSON", g.to_json(), f"{key}_parcels.geojson", "application/geo+json",
                               key=f"{key}-gj", help="WGS 84 GeoJSON, opens in QGIS, ArcGIS Pro or geojson.io")
        c4.caption("Map tools: basemap switcher (satellite, dark, streets, topo) · khasra search · measure · draw and "
                   "download · full screen · my location · live coordinates · minimap. The parcels are synthetic, so they do "
                   "not line up with the real satellite image underneath.")
    return out


def pg_dsn() -> str | None:
    try:
        if "PG_DSN" in st.secrets:
            return st.secrets["PG_DSN"]
    except Exception:          # no secrets file: fine
        pass
    return os.environ.get("PG_DSN")


@st.cache_data(ttl=30, show_spinner=False)
def database_ok(dsn: str | None) -> tuple[bool, str]:
    if not dsn:
        return False, "No database configured (PG_DSN)."
    try:
        import psycopg
        with psycopg.connect(dsn, connect_timeout=3) as c:
            v = c.execute("SELECT postgis_lib_version()").fetchone()[0]
        return True, f"PostGIS {v}"
    except Exception as e:     # noqa: BLE001  report any connection problem to the user
        return False, f"Database not reachable: {e.__class__.__name__}"


def have_mapserver() -> bool:
    return shutil.which("mapserv") is not None


def status(kind: str, text: str) -> None:
    {"tested": st.success, "untested": st.warning, "info": st.info}.get(kind, st.info)(text)


def source(path: str, language: str = "python", lines: int | None = None) -> None:
    code = (ROOT / path).read_text()
    if lines:
        code = "\n".join(code.splitlines()[:lines]) + "\n# ..."
    st.code(code, language=language)


def page_header(title: str, project: str, tools: str) -> None:
    st.title(title)
    st.caption(f"{project} · {tools} · synthetic data, not real land records")
