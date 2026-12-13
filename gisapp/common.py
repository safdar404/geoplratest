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
USE_COLOURS = {"cultivated": "#a3e635", "orchard": "#10b981", "abadi": "#fb923c", "banjar": "#fde047"}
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


def base_map(height_zoom: int = 17, imagery: bool = True) -> folium.Map:
    """Folium (Leaflet) map of the mauza with the 0.5 m orthophoto; no external tiles needed."""
    uri, bounds = ortho_overlay()
    centre = [(bounds[0][0] + bounds[1][0]) / 2, (bounds[0][1] + bounds[1][1]) / 2]
    m = folium.Map(location=centre, zoom_start=height_zoom, tiles=None, max_zoom=21, control_scale=True,
                   prefer_canvas=True)
    if imagery:
        folium.raster_layers.ImageOverlay(image=uri, bounds=bounds, name="Orthophoto 0.5 m (synthetic)").add_to(m)
    m.get_root().header.add_child(folium.Element("<style>.leaflet-container{background:#0b1020}</style>"))
    m.fit_bounds(bounds)
    return m


def add_parcels(m: folium.Map, gdf: gpd.GeoDataFrame, colour_by: str | None = None, name: str = "Parcels",
                fields=("khasra_no", "khewat_no", "land_use"), weight: float = 1.2, fill_opacity: float = .15,
                palette: dict | None = None, line: str = "#ffe14d") -> None:
    g = gdf.to_crs(4326).copy()
    for c in g.columns:
        if c != "geometry" and not pd.api.types.is_numeric_dtype(g[c]):
            g[c] = g[c].astype(str)
    palette = palette or USE_COLOURS

    def style(f):
        v = f["properties"].get(colour_by) if colour_by else None
        return {"color": line, "weight": weight, "fillColor": palette.get(v, v if isinstance(v, str) and v.startswith("#") else "#888888"),
                "fillOpacity": fill_opacity if colour_by else 0.02}

    folium.GeoJson(g, name=name, style_function=style,
                   highlight_function=lambda f: {"weight": 4, "color": "#22d3ee"},
                   tooltip=folium.GeoJsonTooltip(fields=[f for f in fields if f in g.columns])).add_to(m)


def add_highlight(m: folium.Map, gdf: gpd.GeoDataFrame, colour: str = "#ff2e88", name: str = "Highlight",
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
