"""Home hero: a live 3D globe (MapLibre GL JS globe projection) streaming Esri World Imagery, touring the real demo mauza.

The globe flies from orbit to Punjab, lands on Mauza 421 near Lahore and draws the app's own data on the
imagery: parcels extruded by land use, the planted QA errors, crop colours and the road network."""
import json

import geopandas as gpd
import streamlit.components.v1 as components

from gisapp.common import PARCEL_LINE
from gisapp.view3d import RAINBOW, rainbow_palette

LIB = "https://cdn.jsdelivr.net/npm/maplibre-gl@5/dist/"
IMAGERY = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def _rings(geom) -> list:
    polys = getattr(geom, "geoms", [geom])
    return [[[round(x, 7), round(y, 7)] for x, y in g.exterior.coords] for g in polys if g.geom_type == "Polygon"]


def hero_globe(p: gpd.GeoDataFrame, roads: gpd.GeoDataFrame, key: list, height: int = 480) -> None:
    errors = {k["khasra_no"]: k["error"].replace("_", " ") for k in key}
    w = p.to_crs(4326)
    parcels = [{"k": r.khasra_no, "use": r.land_use, "crop": r.crop, "err": errors.get(r.khasra_no, ""),
                "rings": _rings(r.geometry)} for r in w.itertuples()]
    rd = [[[round(x, 7), round(y, 7)] for x, y in g.coords] for g in roads.to_crs(4326).geometry]
    minx, miny, maxx, maxy = w.total_bounds
    data = {"parcels": parcels, "roads": rd, "centre": [(minx + maxx) / 2, (miny + maxy) / 2],
            "use": rainbow_palette(p.land_use), "crop": rainbow_palette(p.crop), "rainbow": RAINBOW, "line": PARCEL_LINE,
            "n": len(p), "nerr": len(key), "nroad": len(rd)}
    components.html(HTML.replace("__LIB__", LIB).replace("__IMAGERY__", IMAGERY)
                    .replace("__DATA__", json.dumps(data)), height=height)


HTML = r"""<!doctype html><html><head><meta charset="utf-8">
<link href="__LIB__maplibre-gl.css" rel="stylesheet">
<link href="https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600;700&display=swap" rel="stylesheet">
<script src="__LIB__maplibre-gl.js"></script>
<style>
html,body{margin:0;height:100%;box-sizing:border-box;padding:4px 6px 14px;background:transparent;font-family:'Public Sans',system-ui,sans-serif;overflow:hidden}
.hero{position:relative;height:100%;border-radius:16px;overflow:hidden;background:#0B1826;
  box-shadow:0 0 0 3px transparent,0 18px 34px -14px rgba(18,38,58,.65)}
.hero:before{content:"";position:absolute;inset:0;z-index:6;border-radius:16px;padding:3px;pointer-events:none;
  background:linear-gradient(90deg,#E53935,#FB8C00,#FDD835,#43A047,#1E88E5,#3949AB,#8E24AA);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude}
#globe{position:absolute;top:0;bottom:0;left:36%;right:0;background:#0B1826}
.text{position:absolute;z-index:2;left:22px;top:50%;width:calc(44% - 22px);box-sizing:border-box;padding:26px 28px;
  transform:translateY(-50%) perspective(900px) rotateY(6deg);transform-origin:left center;
  background:rgba(11,24,38,.66);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);border-radius:14px;
  border:1px solid rgba(255,255,255,.12);box-shadow:0 22px 40px -16px rgba(0,0,0,.7),inset 0 1px 0 rgba(255,255,255,.12);
  color:#fff;pointer-events:none}
h1:after{content:"";display:block;width:120px;height:4px;border-radius:4px;margin-top:.6rem;
  background:linear-gradient(90deg,#E53935,#FB8C00,#FDD835,#43A047,#1E88E5,#3949AB,#8E24AA)}
h1{text-shadow:0 2px 0 rgba(0,0,0,.35),0 8px 18px rgba(0,0,0,.45)}
h1{font-size:2.35rem;font-weight:700;line-height:1.15;margin:0 0 .7rem;letter-spacing:-.01em}
p{color:#D5DFDD;font-size:1rem;line-height:1.6;margin:0 0 .5rem}
p b{color:#fff}.by{color:#FFD84D;font-weight:600;font-size:.9rem;margin-top:.8rem}
.step{position:absolute;z-index:3;right:18px;bottom:34px;max-width:360px;background:rgba(11,24,38,.82);color:#fff;
  backdrop-filter:blur(6px);border:1px solid rgba(255,255,255,.12);border-left:5px solid var(--sc,#FDD835);border-radius:10px;
  box-shadow:0 14px 26px -12px rgba(0,0,0,.7);padding:10px 14px;font-size:.9rem;line-height:1.45;
  transition:opacity .5s}
.step b{display:block;color:var(--sc,#FDD835);font-size:.74rem;letter-spacing:.06em;text-transform:uppercase;margin-bottom:2px}
.dots{position:absolute;z-index:3;right:20px;bottom:14px;display:flex;gap:6px}
.dots i{width:18px;height:4px;border-radius:2px;background:#2E4A66;transition:background .4s,transform .4s}.dots i.on{transform:scaleY(1.4)}
.live{position:absolute;z-index:3;right:18px;top:16px;color:#D5DFDD;font-size:.75rem;background:rgba(11,24,38,.7);
  border-radius:20px;padding:4px 10px}.live:before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;
  background:#4ADE80;margin-right:6px;animation:pulse 1.6s infinite}
@keyframes pulse{50%{opacity:.3}}
.maplibregl-ctrl-attrib{background:rgba(11,24,38,.6)!important;font-size:10px}
.maplibregl-ctrl-attrib a,.maplibregl-ctrl-attrib-inner{color:#8FA5B3!important}
.maplibregl-ctrl-bottom-right{top:44px;bottom:auto}
@media (max-width:860px){#globe{left:0}.live{display:none}
  .text{left:12px;right:12px;width:auto;top:12px;transform:none;padding:14px 16px;background:rgba(11,24,38,.6)}
  .text p{font-size:.82rem;line-height:1.45;margin-bottom:.3rem}.text .by{font-size:.78rem;margin-top:.4rem}
  h1:after{width:80px;height:3px;margin-top:.4rem}
  h1{font-size:1.35rem;margin-bottom:.4rem}.step{bottom:24px;padding:7px 11px;font-size:.8rem;left:14px;right:14px;max-width:none}}
</style></head><body><div class="hero">
<div id="globe"></div>
<div class="text">
  <h1>Land records GIS, built end to end</h1>
  <p>Working projects for every tool in the job description of <b>Assistant Director (GIS Developer)</b>,
  Punjab Land Records Authority: parcel QA, intiqal geometry, imagery, PostGIS, OGC services and web maps,
  all on one demonstration mauza.</p>
  <p class="by">Muhammad Safdar, MSc GIS, 12+ years in GIS, remote sensing and spatial data</p>
</div>
<div class="live">Live satellite imagery</div>
<div class="step" id="step"><b>Earth</b>Esri World Imagery streamed onto a 3D globe</div>
<div class="dots" id="dots"></div>
</div>
<script>
const D = __DATA__;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const [cx, cy] = D.centre;
const H = {abadi: 18, orchard: 10, cultivated: 4, banjar: 2};
const parcels = {type: "FeatureCollection", features: D.parcels.map(q => ({type: "Feature",
  properties: {use: D.use[q.use] || "#6BA644", crop: D.crop[q.crop] || D.use[q.use] || "#6BA644",
               err: q.err ? 1 : 0, h: q.err ? 30 : (H[q.use] || 3)},
  geometry: {type: "MultiPolygon", coordinates: q.rings.map(r => [r])}}))};
const roads = {type: "FeatureCollection", features: D.roads.map(c => ({type: "Feature", properties: {},
  geometry: {type: "LineString", coordinates: c}}))};

const map = new maplibregl.Map({container: "globe", center: [cx - 70, 20], zoom: 1.3, pitch: 0,
  scrollZoom: false, attributionControl: {compact: true}, maxPitch: 75, fadeDuration: 0,
  style: {version: 8, projection: {type: "globe"},
    sky: {"atmosphere-blend": ["interpolate", ["linear"], ["zoom"], 0, 1, 5, 1, 8, 0]},
    sources: {
      esri: {type: "raster", tileSize: 256, maxzoom: 19,
             tiles: ["__IMAGERY__"], attribution: "Imagery © Esri, Maxar, Earthstar Geographics"},
      parcels: {type: "geojson", data: parcels}, roads: {type: "geojson", data: roads}},
    layers: [
      {id: "bg", type: "background", paint: {"background-color": "#0B1826"}},
      {id: "esri", type: "raster", source: "esri"},
      {id: "roads", type: "line", source: "roads", layout: {visibility: "none", "line-cap": "round"},
       paint: {"line-color": "#F4F6F5", "line-width": 5, "line-blur": 1}},
      {id: "parcel-3d", type: "fill-extrusion", source: "parcels", layout: {visibility: "none"},
       paint: {"fill-extrusion-color": ["get", "use"], "fill-extrusion-height": ["get", "h"], "fill-extrusion-opacity": .82, "fill-extrusion-vertical-gradient": true}},
      {id: "parcel-line", type: "line", source: "parcels", layout: {visibility: "none"},
       paint: {"line-color": D.line, "line-width": 1.6}}]}});
map.dragRotate.enable();

const STEPS = [
  ["Earth", "Esri World Imagery streamed onto a 3D globe"],
  ["Punjab, Pakistan", "From orbit to the province, tile by tile"],
  ["Lahore", "Real high-resolution imagery around the demo mauza"],
  ["01 Parcel QA", D.n + " khasras of Mauza 421, extruded by land use, cadastral-yellow boundaries"],
  ["Planted errors", D.nerr + " errors (overlap, gap, invalid geometry, area mismatch...) that every QA tool must find"],
  ["05 Crop monitoring", "The same parcels coloured by crop, as the Rasterio NDVI page classifies them"],
  ["07 Network analysis", D.nroad + " road segments routed with NetworkX and pgRouting"],
  ["10-19 PostGIS, OGC, Web GIS", "One mauza behind every page: SQL, WMS/WFS, Leaflet, OpenLayers, MapLibre"]];
const dots = document.getElementById("dots"), step = document.getElementById("step");
STEPS.forEach(() => dots.appendChild(document.createElement("i")));
function show(i) {
  step.style.opacity = 0;
  setTimeout(() => { step.innerHTML = "<b>" + STEPS[i][0] + "</b>" + STEPS[i][1]; step.style.opacity = 1; }, 300);
  const rc = D.rainbow[i % D.rainbow.length];
  step.style.setProperty("--sc", rc);
  [...dots.children].forEach((d, j) => { d.classList.toggle("on", j <= i); d.style.background = j <= i ? D.rainbow[j % D.rainbow.length] : ""; });
}
function paint(mode) {
  const vis = mode === "off" ? "none" : "visible";
  ["parcel-3d", "parcel-line"].forEach(l => map.setLayoutProperty(l, "visibility", vis));
  if (mode === "off") return;
  const colour = mode === "crop" ? ["get", "crop"] : mode === "err" ? ["case", ["==", ["get", "err"], 1], "#FF2D95", ["get", "use"]] : ["get", "use"];
  map.setPaintProperty("parcel-3d", "fill-extrusion-color", colour);
  map.setPaintProperty("parcel-3d", "fill-extrusion-opacity", mode === "err" ? .9 : .8);
  map.setPaintProperty("parcel-line", "line-color", mode === "err" ? ["case", ["==", ["get", "err"], 1], "#FFFFFF", D.line] : D.line);
}
const fly = (opts, s) => new Promise(done => { map.once("moveend", done); map.flyTo({...opts, duration: s * 1000, essential: true}); });
async function spin(ms) {
  const t0 = performance.now();
  while (performance.now() - t0 < ms) { const c = map.getCenter(); map.jumpTo({center: [c.lng + .25, c.lat]}); await sleep(16); }
}
async function orbit(ms, zoom, pitch) {
  const b0 = map.getBearing(), t0 = performance.now();
  while (performance.now() - t0 < ms) {
    const k = (performance.now() - t0) / ms;
    map.jumpTo({center: [cx, cy], zoom, pitch, bearing: b0 + 70 * k}); await sleep(16);
  }
}
async function tour() {
  for (;;) {
    paint("off"); map.setLayoutProperty("roads", "visibility", "none");
    map.jumpTo({center: [cx - 70, 20], zoom: 1.3, pitch: 0, bearing: 0});
    show(0); await spin(7000);
    show(1); await fly({center: [72.5, 30.8], zoom: 5.2, pitch: 20}, 4); await sleep(2000);
    show(2); await fly({center: [cx, cy], zoom: 11.5, pitch: 40, bearing: 10}, 4); await sleep(1800);
    show(3); paint("use"); await fly({center: [cx, cy], zoom: 16.4, pitch: 58, bearing: 20}, 3.5); await orbit(5000, 16.4, 58);
    show(4); paint("err"); await orbit(6000, 16.6, 55);
    show(5); paint("crop"); await orbit(6000, 16.4, 60);
    show(6); paint("use"); map.setLayoutProperty("roads", "visibility", "visible"); await orbit(6000, 16.2, 50);
    show(7); await orbit(5000, 15.8, 45);
    await fly({center: [cx - 40, 20], zoom: 1.3, pitch: 0, bearing: 0}, 5);
  }
}
map.on("load", tour);
</script></body></html>"""
