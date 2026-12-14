"""Interactive 3D parcel view: MapLibre GL extrusions over Esri World Imagery and the 0.5 m demo orthophoto.

show_3d(gdf, colour="ndvi_mean", height="ndvi_mean") colours numbers with a rainbow ramp (turbo) and text with the
rainbow palette, raises each parcel by a value, and gives the viewer: tilt/rotate, height and opacity sliders,
auto-orbit, 2D/3D switch, orthophoto toggle, khasra search with fly-to, hover details and Save PNG."""
import html
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import streamlit.components.v1 as components
from matplotlib import colormaps

from gisapp.common import PARCEL_LINE, map_height, ortho_overlay

RAINBOW = ["#E53935", "#FB8C00", "#FDD835", "#43A047", "#1E88E5", "#3949AB", "#8E24AA"]   # red → violet
LIB = "https://cdn.jsdelivr.net/npm/maplibre-gl@5/dist/"
IMAGERY = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def rainbow_ramp(values, vmin=None, vmax=None) -> list[str]:
    v = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy(float)
    lo = np.nanmin(v) if vmin is None else vmin
    hi = np.nanmax(v) if vmax is None else vmax
    t = np.clip((v - lo) / ((hi - lo) or 1), 0, 1)
    cmap = colormaps["turbo"]
    return ["#888888" if np.isnan(x) else "#%02x%02x%02x" % tuple(int(c * 255) for c in cmap(.08 + .84 * x)[:3]) for x in t]


def rainbow_palette(categories) -> dict:
    cats = sorted(pd.Series(categories).dropna().astype(str).unique())
    if len(cats) <= len(RAINBOW):
        step = (len(RAINBOW) - 1) / max(len(cats) - 1, 1)
        return {c: RAINBOW[round(i * step)] for i, c in enumerate(cats)}
    return dict(zip(cats, rainbow_ramp(range(len(cats)))))


def show_3d(gdf: gpd.GeoDataFrame, colour: str, height: str | None = None, fields=("khasra_no",), title: str = "3D view",
            key: str = "3d", palette: dict | None = None, max_height_m: float = 45, base_height_m: float = 1.5,
            lines: gpd.GeoDataFrame | None = None, legend_title: str | None = None, vrange=None, height_px: int | None = None) -> None:
    g = gdf.to_crs(4326).reset_index(drop=True)
    vals = g[colour]
    if pd.api.types.is_numeric_dtype(vals):
        lo, hi = vrange or (float(np.nanmin(vals)), float(np.nanmax(vals)))
        colours = rainbow_ramp(vals, lo, hi)
        legend = {"type": "ramp", "min": _fmt(lo), "max": _fmt(hi), "stops": rainbow_ramp(np.linspace(0, 1, 9), 0, 1)}
    else:
        pal = palette or rainbow_palette(vals)
        colours = [pal.get(str(v), "#888888") for v in vals]
        legend = {"type": "cat", "items": [[k, pal[k]] for k in sorted(pal) if k in set(vals.astype(str))]}
    if height:
        hv = pd.to_numeric(g[height], errors="coerce").fillna(0).to_numpy(float)
        span = (hv.max() - hv.min()) or 1
        heights = base_height_m + (hv - hv.min()) / span * max_height_m
    else:
        heights = np.full(len(g), base_height_m * 4)
    feats = []
    for i, r in g.iterrows():
        tip = "".join(f"<tr><td>{html.escape(f.replace('_', ' '))}</td><td><b>{html.escape(_fmt(r[f]))}</b></td></tr>"
                      for f in fields if f in g.columns)
        feats.append({"type": "Feature", "geometry": json.loads(gpd.GeoSeries([r.geometry]).to_json())["features"][0]["geometry"],
                      "properties": {"c": colours[i], "h": round(float(heights[i]), 2), "tip": tip,
                                     "k": str(r.get("khasra_no", i))}})
    line_fc = None
    if lines is not None and not lines.empty:
        line_fc = json.loads(lines.to_crs(4326)[["geometry"]].to_json())
    uri, b = ortho_overlay()
    w, s, e, n = g.total_bounds
    data = {"fc": {"type": "FeatureCollection", "features": feats}, "lines": line_fc, "title": title,
            "legend": legend, "legendTitle": legend_title or colour.replace("_", " "), "bounds": [[w, s], [e, n]],
            "ortho": {"url": uri, "coords": [[b[0][1], b[1][0]], [b[1][1], b[1][0]], [b[1][1], b[0][0]], [b[0][1], b[0][0]]]},
            "line": PARCEL_LINE, "file": key}
    components.html(HTML.replace("__LIB__", LIB).replace("__IMAGERY__", IMAGERY).replace("__DATA__", json.dumps(data)),
                    height=height_px or min(map_height(), 720))


def _fmt(v) -> str:
    if isinstance(v, (float, np.floating)):
        return f"{v:,.3f}" if abs(v) < 10 else f"{v:,.1f}"
    return str(v)


HTML = r"""<!doctype html><html><head><meta charset="utf-8">
<link href="__LIB__maplibre-gl.css" rel="stylesheet">
<link href="https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600;700&display=swap" rel="stylesheet">
<script src="__LIB__maplibre-gl.js"></script>
<style>
html,body{margin:0;height:100%;font-family:'Public Sans',system-ui,sans-serif;background:#0B1826;overflow:hidden}
#map{position:absolute;inset:0;border-radius:10px;overflow:hidden}
.bar{position:absolute;z-index:5;top:8px;left:8px;right:8px;display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;
  padding:7px 10px;background:rgba(255,255,255,.95);border-radius:9px;color:#12263A;font-size:12.5px;
  box-shadow:0 6px 18px rgba(0,0,0,.25);border-top:3px solid transparent;
  border-image:linear-gradient(90deg,#E53935,#FB8C00,#FDD835,#43A047,#1E88E5,#3949AB,#8E24AA) 1}
.bar b.t{font-size:13px;margin-right:4px}
.bar label{display:flex;align-items:center;gap:5px;white-space:nowrap}
.bar input[type=range]{width:90px;accent-color:#3949AB}
.bar button{font:inherit;font-weight:600;border:0;border-radius:6px;padding:5px 10px;cursor:pointer;color:#fff;
  box-shadow:0 2px 0 rgba(0,0,0,.25);transition:transform .1s}
.bar button:active{transform:translateY(1px);box-shadow:none}
.b1{background:#E53935}.b2{background:#FB8C00}.b3{background:#43A047}.b4{background:#1E88E5}.b5{background:#8E24AA}
.bar input[type=text]{font:inherit;width:96px;padding:4px 7px;border:1px solid #DCE3E0;border-radius:6px}
.legend{position:absolute;z-index:5;left:10px;bottom:28px;background:rgba(255,255,255,.95);border-radius:8px;padding:8px 12px;
  font-size:12px;color:#12263A;box-shadow:0 4px 14px rgba(0,0,0,.25);max-width:230px}
.legend b{display:block;margin-bottom:4px;text-transform:capitalize}
.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-2px}
.ramp{height:10px;border-radius:5px;margin:3px 0}.rl{display:flex;justify-content:space-between;color:#5B6B73}
.maplibregl-popup-content{font:12px 'Public Sans',sans-serif;color:#12263A;border-radius:8px;padding:8px 10px}
.maplibregl-popup-content .ttl{font-size:14px;font-weight:700;color:#3949AB;margin-bottom:4px}
.maplibregl-popup-content td{padding:1px 8px 1px 0;text-transform:capitalize}
.maplibregl-ctrl-group{border-radius:8px!important}
</style></head><body><div id="map"></div>
<div class="bar" id="bar"></div><div class="legend" id="legend"></div>
<script>
const D = __DATA__;
const bar = document.getElementById("bar"), lg = document.getElementById("legend");
bar.innerHTML = `<b class="t">${D.title}</b>
 <label>Height ×<input type="range" id="hs" min="0" max="5" step=".1" value="1"><em id="hv">1.0</em></label>
 <label>Opacity<input type="range" id="op" min="10" max="100" value="85"></label>
 <label><input type="checkbox" id="or"> Orthophoto</label>
 <label><input type="text" id="q" placeholder="Khasra 41//8"></label>
 <button class="b1" id="find">Find</button><button class="b2" id="orbit">Orbit ▶</button>
 <button class="b3" id="dim">2D</button><button class="b4" id="reset">Reset</button><button class="b5" id="png">Save PNG</button>`;
lg.innerHTML = "<b>" + D.legendTitle + "</b>" + (D.legend.type === "ramp"
  ? `<div class="ramp" style="background:linear-gradient(90deg,${D.legend.stops.join(",")})"></div><div class="rl"><span>${D.legend.min}</span><span>${D.legend.max}</span></div>`
  : D.legend.items.map(([k, c]) => `<div><i style="background:${c}"></i>${k}</div>`).join(""));
const map = new maplibregl.Map({container: "map", pitch: 60, bearing: -20, maxPitch: 80, canvasContextAttributes: {preserveDrawingBuffer: true},
  bounds: D.bounds, fitBoundsOptions: {padding: 60},
  style: {version: 8, glyphs: "https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf", sources: {
    esri: {type: "raster", tiles: ["__IMAGERY__"], tileSize: 256, maxzoom: 19, attribution: "Imagery © Esri, Maxar, Earthstar Geographics"},
    ortho: {type: "image", url: D.ortho.url, coordinates: D.ortho.coords},
    p: {type: "geojson", data: D.fc}, l: {type: "geojson", data: D.lines || {type: "FeatureCollection", features: []}}},
   layers: [{id: "esri", type: "raster", source: "esri"},
     {id: "ortho", type: "raster", source: "ortho", layout: {visibility: "none"}},
     {id: "lines", type: "line", source: "l", paint: {"line-color": "#F4F6F5", "line-width": 5, "line-blur": 1}},
     {id: "ext", type: "fill-extrusion", source: "p", paint: {"fill-extrusion-color": ["get", "c"],
       "fill-extrusion-height": ["get", "h"], "fill-extrusion-opacity": .85, "fill-extrusion-vertical-gradient": true}},
     {id: "edge", type: "line", source: "p", paint: {"line-color": D.line, "line-width": 1.2}},
     {id: "lbl", type: "symbol", source: "p", minzoom: 16.3, layout: {"text-field": ["get", "k"],
       "text-font": ["Open Sans Semibold"], "text-size": 11.5, "text-padding": 1},
       paint: {"text-color": "#FFFFFF", "text-halo-color": "rgba(0,0,0,.85)", "text-halo-width": 1.6}},
     {id: "sel", type: "line", source: "p", filter: ["==", ["get", "k"], ""], paint: {"line-color": "#fff", "line-width": 4}}]}});
map.addControl(new maplibregl.NavigationControl({visualizePitch: true}), "bottom-right");
map.addControl(new maplibregl.FullscreenControl(), "bottom-right");
map.addControl(new maplibregl.ScaleControl(), "bottom-left");
const $ = id => document.getElementById(id);
let hs = 1, orbit = false, flat = false;
function heights() { map.setPaintProperty("ext", "fill-extrusion-height", ["*", ["get", "h"], flat ? 0 : hs]); }
$("hs").oninput = e => { hs = +e.target.value; $("hv").textContent = hs.toFixed(1); heights(); };
$("op").oninput = e => map.setPaintProperty("ext", "fill-extrusion-opacity", e.target.value / 100);
$("or").onchange = e => map.setLayoutProperty("ortho", "visibility", e.target.checked ? "visible" : "none");
$("dim").onclick = () => { flat = !flat; $("dim").textContent = flat ? "3D" : "2D"; heights();
  map.easeTo({pitch: flat ? 0 : 60, duration: 900}); };
$("reset").onclick = () => { orbit = false; $("orbit").textContent = "Orbit ▶";
  map.fitBounds(D.bounds, {padding: 60, pitch: flat ? 0 : 60, bearing: -20, duration: 1200}); };
$("orbit").onclick = () => { orbit = !orbit; $("orbit").textContent = orbit ? "Orbit ❚❚" : "Orbit ▶"; if (orbit) spin(); };
function spin() { if (!orbit) return; map.setBearing(map.getBearing() + .15); requestAnimationFrame(spin); }
function find() {
  const q = $("q").value.trim(); const f = D.fc.features.find(f => f.properties.k === q);
  if (!f) { $("q").style.borderColor = "#E53935"; return; }
  $("q").style.borderColor = "#43A047"; map.setFilter("sel", ["==", ["get", "k"], q]);
  const xs = [], ys = []; JSON.stringify(f.geometry.coordinates).match(/-?\d+\.?\d*,-?\d+\.?\d*/g).forEach(p => { const [x, y] = p.split(",").map(Number); xs.push(x); ys.push(y); });
  map.fitBounds([[Math.min(...xs), Math.min(...ys)], [Math.max(...xs), Math.max(...ys)]], {padding: 120, maxZoom: 19, pitch: 60, duration: 1500});
  new maplibregl.Popup().setLngLat([(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2])
    .setHTML(card(f.properties)).addTo(map);
}
$("find").onclick = find; $("q").onkeydown = e => { if (e.key === "Enter") find(); };
$("png").onclick = () => { const a = document.createElement("a"); a.href = map.getCanvas().toDataURL("image/png");
  a.download = D.file + "_3d.png"; a.click(); };
const pop = new maplibregl.Popup({closeButton: false, closeOnClick: false});
map.on("mousemove", "ext", e => { map.getCanvas().style.cursor = "pointer";
  if (!clickPop.isOpen()) pop.setLngLat(e.lngLat).setHTML(card(e.features[0].properties)).addTo(map); });
map.on("mouseleave", "ext", () => { map.getCanvas().style.cursor = ""; pop.remove(); });
const card = p => `<div class="ttl">Khasra ${p.k}</div><table>${p.tip}</table>`;
const clickPop = new maplibregl.Popup({maxWidth: "300px", offset: 10});
map.on("click", "ext", e => { const p = e.features[0].properties; pop.remove();
  map.setFilter("sel", ["==", ["get", "k"], p.k]); clickPop.setLngLat(e.lngLat).setHTML(card(p)).addTo(map); });
let touched = false;
map.on("dragstart", () => { touched = true; if (orbit) $("orbit").click(); });
map.getCanvas().addEventListener("wheel", () => touched = true, {passive: true});
// a map in a hidden tab starts at zero size: refit to the parcels whenever it becomes visible or resizes
new ResizeObserver(() => { map.resize(); if (!touched && document.body.clientWidth > 0)
  map.fitBounds(D.bounds, {padding: 60, pitch: flat ? 0 : 60, bearing: -20, duration: 0}); }).observe(document.body);
</script></body></html>"""
