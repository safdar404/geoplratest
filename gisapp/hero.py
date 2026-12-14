"""Home hero: a live 3D globe (CesiumJS) streaming Esri World Imagery, touring the real demo mauza.

The globe flies from orbit to Punjab, lands on Mauza 421 near Lahore and draws the app's own data on the
imagery: parcels extruded by land use, the planted QA errors, crop colours and the road network."""
import json

import geopandas as gpd
import streamlit.components.v1 as components

from gisapp.common import CROP_COLOURS, PARCEL_LINE, USE_COLOURS

CESIUM = "https://cdn.jsdelivr.net/npm/cesium@1.123.0/Build/Cesium/"
IMAGERY = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def _rings(geom) -> list:
    polys = getattr(geom, "geoms", [geom])
    return [[[round(x, 7), round(y, 7)] for x, y in g.exterior.coords] for g in polys if g.geom_type == "Polygon"]


def hero_globe(p: gpd.GeoDataFrame, roads: gpd.GeoDataFrame, key: list, height: int = 460) -> None:
    errors = {k["khasra_no"]: k["error"].replace("_", " ") for k in key}
    w = p.to_crs(4326)
    parcels = [{"k": r.khasra_no, "use": r.land_use, "crop": r.crop, "err": errors.get(r.khasra_no, ""),
                "rings": _rings(r.geometry)} for r in w.itertuples()]
    rd = [[[round(x, 7), round(y, 7)] for x, y in g.coords] for g in roads.to_crs(4326).geometry]
    minx, miny, maxx, maxy = w.total_bounds
    data = {"parcels": parcels, "roads": rd, "centre": [(minx + maxx) / 2, (miny + maxy) / 2],
            "use": USE_COLOURS, "crop": CROP_COLOURS, "line": PARCEL_LINE,
            "n": len(p), "nerr": len(key), "nroad": len(rd)}
    components.html(HTML.replace("__CESIUM__", CESIUM).replace("__IMAGERY__", IMAGERY)
                    .replace("__DATA__", json.dumps(data)), height=height)


HTML = r"""<!doctype html><html><head><meta charset="utf-8">
<link href="__CESIUM__Widgets/widgets.css" rel="stylesheet">
<link href="https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600;700&display=swap" rel="stylesheet">
<script src="__CESIUM__Cesium.js"></script>
<style>
html,body{margin:0;height:100%;background:transparent;font-family:'Public Sans',system-ui,sans-serif;overflow:hidden}
.hero{position:relative;height:100%;border-radius:10px;overflow:hidden;background:#0B1826}
#globe{position:absolute;top:0;bottom:0;left:36%;right:0}
.text{position:absolute;z-index:2;left:0;top:0;bottom:0;width:44%;box-sizing:border-box;padding:34px 36px;
  display:flex;flex-direction:column;justify-content:center;color:#fff;pointer-events:none}
h1{font-size:2.35rem;font-weight:700;line-height:1.15;margin:0 0 .7rem;letter-spacing:-.01em}
p{color:#D5DFDD;font-size:1rem;line-height:1.6;margin:0 0 .5rem}
p b{color:#fff}.by{color:#FFD84D;font-weight:600;font-size:.9rem;margin-top:.8rem}
.step{position:absolute;z-index:3;right:18px;bottom:34px;max-width:360px;background:rgba(11,24,38,.86);color:#fff;
  border:1px solid #24405E;border-left:3px solid #FFD84D;border-radius:8px;padding:10px 14px;font-size:.9rem;line-height:1.45;
  transition:opacity .5s}
.step b{display:block;color:#FFD84D;font-size:.74rem;letter-spacing:.06em;text-transform:uppercase;margin-bottom:2px}
.dots{position:absolute;z-index:3;right:20px;bottom:14px;display:flex;gap:6px}
.dots i{width:18px;height:3px;border-radius:2px;background:#2E4A66;transition:background .4s}.dots i.on{background:#FFD84D}
.live{position:absolute;z-index:3;right:18px;top:16px;color:#D5DFDD;font-size:.75rem;background:rgba(11,24,38,.7);
  border-radius:20px;padding:4px 10px}.live:before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;
  background:#4ADE80;margin-right:6px;animation:pulse 1.6s infinite}
@keyframes pulse{50%{opacity:.3}}
.cesium-viewer-bottom{left:auto!important;right:18px;bottom:auto!important;top:44px}
.cesium-credit-textContainer,.cesium-credit-textContainer a{color:#8FA5B3!important;font-size:10px}
.cesium-credit-logoContainer{display:none!important}
@media (max-width:860px){#globe{left:0}.text{width:100%;background:rgba(11,24,38,.72);padding:24px}
  h1{font-size:1.7rem}.step{left:14px;right:14px;max-width:none}}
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
const C = Cesium, deg = C.Math.toRadians, sleep = ms => new Promise(r => setTimeout(r, ms));
const viewer = new C.Viewer("globe", {
  baseLayer: new C.ImageryLayer(new C.UrlTemplateImageryProvider({url: "__IMAGERY__", maximumLevel: 19,
    credit: "Imagery: Esri, Maxar, Earthstar Geographics"})),
  animation: false, timeline: false, baseLayerPicker: false, geocoder: false, homeButton: false, sceneModePicker: false,
  navigationHelpButton: false, fullscreenButton: false, infoBox: false, selectionIndicator: false,
  skyBox: false, contextOptions: {webgl: {alpha: true}}});
const scene = viewer.scene;
scene.backgroundColor = C.Color.TRANSPARENT;
scene.skyAtmosphere.show = true;
scene.globe.showGroundAtmosphere = true;
scene.globe.maximumScreenSpaceError = 1.5;
scene.screenSpaceCameraController.enableZoom = false;   // page scroll keeps working; drag still rotates

const STEPS = [
  ["Earth", "Esri World Imagery streamed onto a 3D globe"],
  ["Punjab, Pakistan", "From orbit to the province, tile by tile"],
  ["Lahore", "Real 0.5 m class imagery of the mauza's surroundings"],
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
  [...dots.children].forEach((d, j) => d.classList.toggle("on", j <= i));
}

// The app's own data, drawn on the imagery
const H = {abadi: 14, orchard: 7, cultivated: 2.5, banjar: 1};
const col = (hex, a) => C.Color.fromCssColorString(hex).withAlpha(a);
const parcels = [];
for (const q of D.parcels) for (const ring of q.rings) {
  const h = q.err ? 22 : (H[q.use] || 2);
  const flat = ring.flat();
  const fill = viewer.entities.add({show: false, polygon: {hierarchy: C.Cartesian3.fromDegreesArray(flat),
    height: 0, extrudedHeight: h, material: col(D.use[q.use] || "#6BA644", .72)}});
  const edge = viewer.entities.add({show: false, polyline: {positions: C.Cartesian3.fromDegreesArrayHeights(
    ring.flatMap(([x, y]) => [x, y, h + .3])), width: 1.6, material: col(D.line, .95)}});
  parcels.push({q, fill, edge});
}
const roads = D.roads.map(r => viewer.entities.add({show: false, polyline: {positions:
  C.Cartesian3.fromDegreesArrayHeights(r.flatMap(([x, y]) => [x, y, 4])), width: 5,
  material: new C.PolylineGlowMaterialProperty({glowPower: .25, color: C.Color.fromCssColorString("#F4F6F5")})}}));
function paint(mode) {
  for (const {q, fill, edge} of parcels) {
    fill.show = edge.show = mode !== "off";
    if (mode === "off") continue;
    let c = D.use[q.use] || "#6BA644", a = .72;
    if (mode === "crop") c = D.crop[q.crop] || c;
    if (mode === "err") { c = q.err ? "#E5484D" : c; a = q.err ? .9 : .35; }
    fill.polygon.material = col(c, a);
    edge.polyline.material = col(q.err && mode === "err" ? "#FFFFFF" : D.line, .95);
  }
}

const [cx, cy] = D.centre;
let spinning = true;
scene.postRender.addEventListener(() => { if (spinning) viewer.camera.rotate(C.Cartesian3.UNIT_Z, -0.0012); });
const fly = (lon, lat, h, s, heading = 0, pitch = -90) => new Promise(done => viewer.camera.flyTo({
  destination: C.Cartesian3.fromDegrees(lon, lat, h), duration: s,
  orientation: {heading: deg(heading), pitch: deg(pitch), roll: 0}, complete: done, cancel: done}));
async function orbit(ms, rangeM, pitch) {
  const target = C.Cartesian3.fromDegrees(cx, cy, 0), t0 = performance.now();
  while (performance.now() - t0 < ms) {
    const k = (performance.now() - t0) / ms;
    viewer.camera.lookAt(target, new C.HeadingPitchRange(deg(15 + 70 * k), deg(pitch), rangeM));
    await sleep(16);
  }
  viewer.camera.lookAtTransform(C.Matrix4.IDENTITY);
}

async function tour() {
  for (;;) {
    paint("off"); roads.forEach(r => r.show = false);
    viewer.camera.setView({destination: C.Cartesian3.fromDegrees(cx - 70, cy - 5, 2.1e7)});
    spinning = true; show(0); await sleep(7000); spinning = false;
    show(1); await fly(72.5, 30.8, 2.4e6, 4); await sleep(2200);
    show(2); await fly(cx, cy - 0.02, 3.2e4, 4, 0, -70); await sleep(1800);
    show(3); paint("use"); await orbit(7000, 1500, -38);
    show(4); paint("err"); await orbit(6000, 1300, -45);
    show(5); paint("crop"); await orbit(6000, 1500, -40);
    show(6); paint("use"); roads.forEach(r => r.show = true); await orbit(6000, 1700, -55);
    show(7); await orbit(5000, 2300, -60);
    await fly(cx - 20, cy, 1.6e7, 4.5);
  }
}
tour();
</script></body></html>"""
