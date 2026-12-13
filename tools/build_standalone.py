"""
Build single-file versions of the web-map projects (16-19) for publishing as static pages:
the GeoJSON, image bounds and orthophotos the page uses are embedded as window.EMBED
(JSON and data: URIs), so the page needs no server and no other files.

    python tools/build_standalone.py            # -> dist/<project>.html
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "data" / "mauza_421" / "web"
PROJECTS = ["16_leaflet_citizen_viewer", "17_openlayers_utm_survey", "18_maplibre_crop_analytics", "19_arcgis_maps_sdk_viewer"]


def embed_for(html: str) -> dict:
    out = {}
    for f in sorted(ASSETS.iterdir()):
        if f.name not in html:
            continue
        if f.suffix in (".json", ".geojson"):
            out[f.name] = json.loads(f.read_text())
        elif f.suffix == ".jpg":
            out[f.name] = "data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode()
    return out


def build(project: str) -> Path:
    src = (ROOT / "projects" / project / "index.html").read_text()
    payload = json.dumps(embed_for(src), separators=(",", ":")).replace("</", "<\\/")
    tag = f"<script>window.EMBED={payload};</script>\n"
    i = src.index("<script src=") if "<script src=" in src else src.index("</head>")
    i = min(i, src.index("</head>"))                    # define EMBED before any page script runs
    out = ROOT / "dist" / f"{project}.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(src[:i] + tag + src[i:])
    return out


if __name__ == "__main__":
    for p in PROJECTS:
        f = build(p)
        print(f"{f.relative_to(ROOT)}  {f.stat().st_size / 1024:.0f} KB")
