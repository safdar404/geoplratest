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
    m = folium.Map(location=centre, zoom_start=height_zoom, tiles=None, max_zoom=22, control_scale=True,
                   zoomSnap=0.1, zoomDelta=0.5, wheelPxPerZoomLevel=90)
    for i, (name, (url, attr, nz)) in enumerate(BASEMAPS.items()):
        folium.TileLayer(url, attr=attr, name=name, max_native_zoom=nz, max_zoom=22, overlay=False, show=i == 0,
                         subdomains="abcd" if "{s}" in url else "abc", crossOrigin="anonymous").add_to(m)
    folium.TileLayer(LABELS[0], attr=LABELS[1], name="Place names", overlay=True, show=False, max_native_zoom=19,
                     max_zoom=22, crossOrigin="anonymous").add_to(m)
    if imagery:
        folium.raster_layers.ImageOverlay(image=uri, bounds=bounds, name="Orthophoto 0.5 m",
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
    gj._gs_colour = line
    gj.add_to(m)
    if "khasra_no" in g.columns and not hasattr(m, "_gs_search"):
        m._gs_search = gj
    if colour_by and colour_by != "colour" and not hasattr(m, "_gs_legend"):
        m._gs_legend = {str(v): palette.get(v, "#888888") for v in sorted(g[colour_by].dropna().unique())}
    m._gs_geojson = g
    if not hasattr(m, "_gs_fit"):
        w, s_, e, n = g.total_bounds
        m._gs_fit = [[s_, w], [n, e]]


def add_highlight(m: folium.Map, gdf: gpd.GeoDataFrame, colour: str = PINK, name: str = "Highlight",
                  fields=None, fill_opacity: float = .55) -> None:
    if gdf.empty:
        return
    g = gdf.to_crs(4326).copy()
    for c in g.columns:
        if c != "geometry" and not pd.api.types.is_numeric_dtype(g[c]):
            g[c] = g[c].astype(str)
    kw = {"tooltip": folium.GeoJsonTooltip(fields=fields)} if fields else {}
    gj = folium.GeoJson(g, name=name, style_function=lambda f: {"color": colour, "weight": 3, "fillColor": colour,
                                                              "fillOpacity": fill_opacity}, **kw)
    gj._gs_colour = colour
    gj.add_to(m)


def add_legend(m: folium.Map, items: dict, title: str = "") -> None:
    m._gs_legend = items
    m._gs_legend_title = title


def map_height() -> int:
    return int(st.session_state.get("map_height", 760))


TOOLBAR_JS = r"""
(function(){
  var map = %(map)s, cfg = %(cfg)s;
  var bases = {}, overs = {};
  cfg.bases.forEach(function(b){ bases[b.name] = eval(b.v); });
  cfg.overs.forEach(function(o){ overs[o.name] = {layer: eval(o.v), kind: o.kind}; });
  var current = cfg.bases.length ? cfg.bases[0].name : null;
  var bar = L.DomUtil.create('div', 'gs-bar', map.getContainer());
  L.DomEvent.disableClickPropagation(bar); L.DomEvent.disableScrollPropagation(bar);
  var h = '<div class="gs-brand-m"><img src="' + cfg.icon + '" alt=""><span><b>' + cfg.title + '</b><small>Test-GeoStack</small></span></div>';
  h += '<label class="gs-grp" title="Basemap">🛰️<select class="gs-base">' + cfg.bases.map(function(b){
         return '<option' + (b.name === current ? ' selected' : '') + '>' + b.name + '</option>'; }).join('') + '</select></label>';
  h += '<div class="gs-grp gs-layers">' + cfg.overs.map(function(o, i){
         return '<label class="gs-chip" title="Show or hide"><input type="checkbox" data-i="' + i + '"' + (o.on ? ' checked' : '') +
                '><i style="background:' + o.colour + '"></i>' + o.name + '</label>'; }).join('') + '</div>';
  if (cfg.hasImage) h += '<label class="gs-grp gs-rng" title="Orthophoto transparency: slide left to see the satellite image underneath">' +
         'Ortho<input type="range" class="gs-img" min="0" max="100" value="100"><em>100%%</em></label>';
  h += '<label class="gs-grp gs-rng" title="Parcels and other vector layers: transparency">Vectors' +
       '<input type="range" class="gs-vec" min="0" max="100" value="100"><em>100%%</em></label>';
  h += '<div class="gs-grp gs-acts"><button class="gs-fit" title="Fit the data to the map canvas">⤢ Fit</button>' +
       '<button class="gs-png" title="Download this view as a PNG image">📷 PNG</button>' +
       '<button class="gs-gj" title="Download the visible vector layers as GeoJSON">⬇ GeoJSON</button></div>';
  bar.innerHTML = h;
  function place(){ var t = bar.offsetHeight + 8;
    map.getContainer().querySelectorAll('.leaflet-top').forEach(function(e){ e.style.top = t + 'px'; }); }
  function fit(){ map.invalidateSize(); if (cfg.fit) map.fitBounds(cfg.fit, {padding: [14, 14]}); }
  bar.querySelector('.gs-base').onchange = function(e){
    if (current && bases[current]) map.removeLayer(bases[current]);
    current = e.target.value; bases[current].addTo(map); bases[current].bringToBack(); };
  bar.querySelectorAll('.gs-chip input').forEach(function(c){ c.onchange = function(){
    var o = cfg.overs[+c.dataset.i], l = overs[o.name].layer;
    if (c.checked) l.addTo(map); else map.removeLayer(l); applyVec(); }; });
  var imgR = bar.querySelector('.gs-img');
  if (imgR) imgR.oninput = function(){ imgR.nextSibling.textContent = imgR.value + '%%';
    Object.values(overs).forEach(function(o){ if (o.kind === 'image') o.layer.setOpacity(imgR.value / 100); }); };
  var vecR = bar.querySelector('.gs-vec');
  function applyVec(){ vecR.nextSibling.textContent = vecR.value + '%%';
    map.getPanes().overlayPane.querySelectorAll('svg, canvas').forEach(function(e){ e.style.opacity = vecR.value / 100; });
    map.getPanes().markerPane.style.opacity = vecR.value / 100; }
  vecR.oninput = applyVec;
  bar.querySelector('.gs-fit').onclick = function(){ auto = true; fit(); };
  bar.querySelector('.gs-gj').onclick = function(){
    var fc = {type: 'FeatureCollection', features: []};
    Object.keys(overs).forEach(function(n){ var l = overs[n].layer;
      if (overs[n].kind === 'vector' && map.hasLayer(l) && l.toGeoJSON) {
        var g = l.toGeoJSON(); (g.features || [g]).forEach(function(f){ f.properties = f.properties || {}; f.properties._layer = n; fc.features.push(f); }); } });
    save(new Blob([JSON.stringify(fc)], {type: 'application/geo+json'}), cfg.file + '.geojson'); };
  var shooter = (L.simpleMapScreenshoter ? L.simpleMapScreenshoter({hidden: true, preventDownload: true, mimeType: 'image/png',
      hideElementsWithSelectors: ['.leaflet-control-container', '.gs-bar'],
      caption: function(){ return cfg.title + ' · Test-GeoStack · Muhammad Safdar · ' + new Date().toLocaleString(); },
      captionFontSize: 14, captionFont: 'Arial', captionColor: '#e7ecf3', captionBgColor: '#0a0e17', captionOffset: 6}).addTo(map) : null);
  bar.querySelector('.gs-png').onclick = function(){ var b = this; if (!shooter) return;
    b.textContent = '⏳ PNG'; shooter.takeScreen('blob').then(function(blob){ save(blob, cfg.file + '.png'); b.textContent = '📷 PNG'; })
      .catch(function(e){ b.textContent = '⚠ PNG'; console.error(e); }); };
  function save(blob, name){ var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click(); setTimeout(function(){ URL.revokeObjectURL(a.href); a.remove(); }, 1500); }
  var auto = true;                       // keep the data fitted to the canvas until the user pans or zooms
  map.on('dragstart', function(){ auto = false; });
  map.getContainer().addEventListener('wheel', function(){ auto = false; }, {passive: true});
  map.getContainer().querySelectorAll('.leaflet-control-zoom a').forEach(function(a){ a.addEventListener('click', function(){ auto = false; }); });
  function refit(){ place(); if (auto) fit(); }
  place(); fit(); [80, 300, 900].forEach(function(t){ setTimeout(refit, t); });
  if (window.ResizeObserver) new ResizeObserver(function(){ refit(); }).observe(map.getContainer());
  window.addEventListener('resize', refit);
  map.on('enterFullscreen exitFullscreen fullscreenchange', function(){ setTimeout(function(){ place(); fit(); }, 250); });
})();
"""

TOOLBAR_CSS = f"""
.gs-bar{{position:absolute;top:8px;left:8px;right:8px;z-index:1000;display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;
  padding:6px 10px;background:{BG}e8;backdrop-filter:blur(6px);border:1px solid #25324a;border-radius:12px;color:#e7ecf3;
  font:12px Inter,system-ui,sans-serif;box-shadow:0 12px 30px -16px #000}}
.gs-brand-m{{display:flex;align-items:center;gap:8px;padding-right:6px;border-right:1px solid #25324a}}
.gs-brand-m img{{width:26px;height:26px}} .gs-brand-m b{{display:block;font-size:12.5px;color:#e7ecf3;white-space:nowrap}}
.gs-brand-m small{{display:block;font:italic 11px 'Instrument Serif',Georgia,serif;color:{TEAL}}}
.gs-grp{{display:flex;align-items:center;gap:6px;color:#98a3b6}}
.gs-bar select{{background:{SURFACE};color:#e7ecf3;border:1px solid #25324a;border-radius:8px;padding:3px 6px;font:12px Inter,sans-serif}}
.gs-layers{{flex-wrap:wrap;gap:4px}}
.gs-chip{{display:flex;align-items:center;gap:5px;padding:3px 8px;border:1px solid #25324a;border-radius:999px;background:{SURFACE};
  color:#e7ecf3;cursor:pointer;white-space:nowrap}}
.gs-chip input{{margin:0;accent-color:{TEAL}}} .gs-chip i{{width:9px;height:9px;border-radius:2px;display:inline-block}}
.gs-rng input{{width:90px;accent-color:{TEAL}}} .gs-rng em{{font-style:normal;color:{TEAL};width:34px}}
.gs-acts{{margin-left:auto}}
.gs-acts button{{background:linear-gradient(90deg,{TEAL},{SKY});color:#04201c;border:0;border-radius:8px;padding:4px 9px;
  font:600 12px Inter,sans-serif;cursor:pointer}}
.gs-acts button:hover{{filter:brightness(1.1);box-shadow:0 0 0 2px {VIOLET}66}}
"""


def _toolbar(m: folium.Map, title: str, key: str) -> None:
    """The map's header bar: title, basemap, layer chips, transparency sliders, fit / PNG / GeoJSON."""
    from branca.element import MacroElement
    from folium.elements import JSCSSMixin
    from jinja2 import Template
    bases, overs, has_image = [], [], False
    for child in m._children.values():
        name = getattr(child, "layer_name", None)
        if isinstance(child, folium.TileLayer):
            (overs if child.overlay else bases).append(
                {"name": name, "v": child.get_name(), "kind": "tiles", "on": bool(child.show), "colour": "#98a3b6"})
        elif isinstance(child, folium.raster_layers.ImageOverlay):
            has_image = True
            overs.append({"name": name, "v": child.get_name(), "kind": "image", "on": True, "colour": AMBER})
        elif isinstance(child, (folium.GeoJson, folium.FeatureGroup)):
            colour = getattr(child, "_gs_colour", TEAL)
            overs.append({"name": name, "v": child.get_name(), "kind": "vector", "on": True, "colour": colour})
    icon = "data:image/svg+xml;base64," + base64.b64encode((ROOT / "gisapp" / "assets" / "icon.svg").read_bytes()).decode()
    cfg = {"bases": bases, "overs": overs, "hasImage": has_image, "title": title, "icon": icon, "file": key,
           "fit": getattr(m, "_gs_fit", None) or getattr(m, "_gs_bounds", None)}

    class Toolbar(JSCSSMixin, MacroElement):
        default_js = [("simple_map_screenshoter",
                       "https://cdn.jsdelivr.net/npm/leaflet-simple-map-screenshoter@0.5.0/dist/leaflet-simple-map-screenshoter.js")]

    el = Toolbar()
    el._template = Template("{% macro script(this, kwargs) %}" +
                            TOOLBAR_JS % {"map": m.get_name(), "cfg": json.dumps(cfg)} + "{% endmacro %}")
    m.add_child(el)


def fit_to(m: folium.Map, gdf: gpd.GeoDataFrame, pad: float = 0.0) -> None:
    """Make the map open fitted to these features (they fill the canvas)."""
    w, s_, e, n = gdf.to_crs(4326).total_bounds
    dx, dy = (e - w) * pad, (n - s_) * pad
    m._gs_fit = [[s_ - dy, w - dx], [n + dy, e + dx]]


def show_map(m: folium.Map, key: str = "map", returned: list | None = None, height: int | None = None,
             downloads: bool = True, title: str | None = None):
    """Add the header bar and map tools, render full width, and keep the map's HTML for reports.
    Returns st_folium's output."""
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
    if getattr(m, "_gs_legend", None):
        rows = "".join(f"<div><i style='background:{c}'></i>{k}</div>" for k, c in m._gs_legend.items())
        ltitle = getattr(m, "_gs_legend_title", "")
        _inject(m, legend_html=f"{'<b>' + ltitle + '</b><br>' if ltitle else ''}{rows}")
    _inject(m, TOOLBAR_CSS)
    _toolbar(m, title or getattr(m, "_gs_title", None) or key.replace("_", " ").title(), key)
    out = st_folium(m, height=height or map_height(), use_container_width=True, key=key,
                    returned_objects=(returned or []) + ["all_drawings"])
    m._gs_html = m.get_root().render()
    st.session_state.setdefault("_gs_maps", {})[key] = m._gs_html
    drawn = (out or {}).get("all_drawings") or []
    m._gs_drawn = drawn
    if downloads:
        c1, c2 = st.columns([1, 5])
        c1.download_button(f"⬇ My drawings ({len(drawn)})", json.dumps({"type": "FeatureCollection", "features": drawn}),
                           f"{key}_drawings.geojson", "application/geo+json", key=f"{key}-draw", disabled=not drawn,
                           help="Draw on the map with the pencil tools, then download as GeoJSON")
        c2.caption("**Map header bar:** basemap · layers on/off · **Ortho** and **Vectors** transparency (slide left to see the "
                   "satellite image underneath) · ⤢ Fit · 📷 PNG · ⬇ GeoJSON.  **Tools:** khasra search · measure · draw · "
                   "full screen · my location · coordinates · minimap. The parcels are synthetic, so they do not line up "
                   "with the real satellite image.")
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
