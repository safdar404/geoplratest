"""
Flagship B: LRMIS parcel platform. One web app over the full stack:

  PostGIS (project 10: schema, triggers, QA and mutation procedures)
   -> FastAPI REST API (project 14: roles, GeoJSON, error mapping)
   -> this server: the API plus a Leaflet single-page app for record centres

    PG_DSN="dbname=lrmis user=gis password=gis host=localhost" uvicorn server:app --port 8000
    # open http://localhost:8000/   (sign in as patwari or officer with the demo keys shown on screen)
"""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "projects" / "14_fastapi_parcel_api"))
from app.main import app  # noqa: E402  (the API of project 14)

app.title = "LRMIS parcel platform (demo)"
app.mount("/assets", StaticFiles(directory=ROOT / "data" / "mauza_421" / "web"), name="assets")
app.mount("/static", StaticFiles(directory=HERE / "web"), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(HERE / "web" / "index.html")
