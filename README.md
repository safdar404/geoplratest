# Test-GeoStack · GIS developer portfolio

**Muhammad Safdar** · MSc GIS · 12+ years in GIS, remote sensing and spatial data · [LinkedIn](https://www.linkedin.com/in/safdar-geoai/) · [Portfolio](https://safdar404.github.io/)

Working projects for every tool and library in the job description of **Assistant Director (GIS Developer), Punjab Land Records Authority** (August 2026 advertisement), built on one shared, realistic land-record dataset: a synthetic Punjab mauza with murabbas, killas, khasras, khewats, owners and shares, an orthophoto, multispectral imagery, a road network, GNSS survey points and a contractor delivery with planted errors.

> All data is synthetic. No real owner, parcel or record is used. Not affiliated with PLRA.

**81 Python tests (including every page of the Streamlit app) and 20 .NET checks pass** on every push in GitHub Actions, against a real PostGIS service; an equivalent Azure DevOps pipeline is included.

[![ci](https://github.com/safdar404/geoplratest/actions/workflows/ci.yml/badge.svg)](https://github.com/safdar404/geoplratest/actions/workflows/ci.yml)

## The whole portfolio in one app: Streamlit + Docker

Every map opens **fitted to its data** and has a **header bar**: the Test-GeoStack logo and map title, a basemap switch (Esri World Imagery satellite, dark, streets, topographic, light), layer chips, **Ortho** and **Vectors** transparency sliders to see the satellite image underneath, ⤢ Fit, 📷 PNG and ⬇ GeoJSON. Every finished task (QA run, taqseem, girdawari check, access analysis, geocoding, ETL, intiqal, pipeline run) ends with a panel to **📄 Generate report** (stand-alone HTML with the interactive map; print to PDF), **🗜 Download all** (ZIP: report, map, CSV tables, GeoJSON layers) and **🔗 Share** (a link that reopens the page with the same inputs, plus WhatsApp, e-mail, LinkedIn and X).

`streamlit_app.py` puts every project on one site: maps over the orthophoto, the QA tools, a live intiqal workflow against PostGIS, live WMS/WFS from MapServer, the four web map libraries and the code of the licensed-software projects.

**Ready-made Docker images** (built and published by GitHub Actions on every push, then pulled and smoke-tested with PostGIS and MapServer):

```bash
# App only, nothing to build (all pages except the live database ones)
docker run -d --name test-geostack -p 8501:8501 ghcr.io/safdar404/test-geostack:latest

# Whole stack from the published images: PostGIS + data loader + app  →  http://localhost:8501
curl -O https://raw.githubusercontent.com/safdar404/geoplratest/main/docker-compose.ghcr.yml
docker compose -f docker-compose.ghcr.yml up -d
```

| Way to run | Command | What works |
| --- | --- | --- |
| Docker, whole stack | `docker compose up --build streamlit` → http://localhost:8501 | everything, including the PostGIS and MapServer pages |
| Docker, app only | `docker build -f docker/streamlit.Dockerfile -t test-geostack .` then `docker run -p 8501:8501 test-geostack` | all pages except the live database ones |
| Local Python | `pip install -r requirements.txt` then `streamlit run streamlit_app.py` | as above; set `PG_DSN` for the database pages |
| Streamlit Community Cloud | see below | all pages; add a `PG_DSN` secret for the database pages |

**Deploy free on Streamlit Community Cloud:** sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub → *Create app* → repository `safdar404/geoplratest`, branch `main`, main file `streamlit_app.py`, Python 3.12 (under *Advanced settings*) → *Deploy*. For the live database pages, create a free PostGIS database (Neon or Supabase, then `CREATE EXTENSION postgis;`) and paste its connection string as `PG_DSN` in *App settings → Secrets* (format in [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example)); the app loads the schema and data itself on first open.

**Deploy the container on Azure or AWS:** push the image to Azure Container Registry or Amazon ECR and run it on Azure Container Apps or AWS App Runner (port 8501), with `PG_DSN` pointing to Azure Database for PostgreSQL or Amazon RDS with PostGIS. Notes in [`docker/README.md`](docker/README.md).

## Skill matrix: job description → project

| Skill group in the job description | Tools named | Where it is shown |
| --- | --- | --- |
| GIS platforms | ArcGIS Pro, Enterprise, Server, Online, QGIS, GeoServer | [09 ArcPy toolbox](projects/09_arcpy_cadastre_toolbox) · [13 GeoServer + MapServer](projects/13_ogc_services_mapserver_geoserver) · [19 ArcGIS Maps SDK](projects/19_arcgis_maps_sdk_viewer) · every output opens in QGIS |
| Programming | Python, JavaScript, SQL, C#/.NET | Python 01-08, 14 · JavaScript 16-19 · SQL 10-12 · C# [15](projects/15_dotnet_parcel_api) |
| Web GIS | ArcGIS Maps SDK for JS, Leaflet, OpenLayers, Mapbox GL JS | [16 Leaflet](projects/16_leaflet_citizen_viewer) · [17 OpenLayers](projects/17_openlayers_utm_survey) · [18 MapLibre/Mapbox GL](projects/18_maplibre_crop_analytics) · [19 ArcGIS](projects/19_arcgis_maps_sdk_viewer) |
| Spatial databases | PostgreSQL/PostGIS, SQL Server Spatial, Oracle Spatial | [10 PostGIS](projects/10_postgis_lrmis_db) · [11 SQL Server](projects/11_sqlserver_spatial) · [12 Oracle](projects/12_oracle_spatial) |
| Data formats | Shapefile, GeoJSON, KML/KMZ, GeoTIFF, File Geodatabase, CSV | [03 GDAL ETL](projects/03_gdal_ogr_etl) · [04 Fiona](projects/04_fiona_stream_validator) · [09 ArcPy](projects/09_arcpy_cadastre_toolbox) (file geodatabase) |
| Spatial analysis | Buffer/overlay, spatial joins, network analysis, geocoding, coordinate transformations | [01](projects/01_geopandas_parcel_qa) · [07 network](projects/07_network_analysis_access) · [08 geocoding](projects/08_geocoding_mauza_gazetteer) · [06 PyProj](projects/06_pyproj_gnss_transformer) |
| GIS services | REST APIs, WMS, WFS, WMTS, feature and map services | [13 OGC services](projects/13_ogc_services_mapserver_geoserver) · [14 FastAPI](projects/14_fastapi_parcel_api) · [15 .NET](projects/15_dotnet_parcel_api) |
| Python GIS libraries | GeoPandas, GDAL/OGR, Shapely, Rasterio, Fiona, PyProj, ArcPy | one project each: 01, 03, 02, 05, 04, 06, 09 |
| Database skills | SQL, stored procedures, spatial queries, spatial indexing, query optimisation | [10](projects/10_postgis_lrmis_db): triggers, PL/pgSQL workflow, `EXPLAIN ANALYZE` on 330,000 parcels |
| Version control and DevOps | Git, GitHub, Azure DevOps | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) · [`azure-pipelines.yml`](azure-pipelines.yml) |
| Cloud and containers | Azure, AWS, Docker | [`docker-compose.yml`](docker-compose.yml), [`docker/`](docker) with Azure and AWS deployment notes |

## Projects

| # | Project | Main tools | Status |
| --- | --- | --- | --- |
| 01 | [Cadastral parcel QA](projects/01_geopandas_parcel_qa) | GeoPandas | tested |
| 02 | [Mutation geometry engine](projects/02_shapely_mutation_engine) | Shapely 2 | tested |
| 03 | [Contractor delivery ETL](projects/03_gdal_ogr_etl) | GDAL/OGR, COG | tested |
| 04 | [Streaming validator, Urdu encodings](projects/04_fiona_stream_validator) | Fiona | tested |
| 05 | [Crop monitoring and girdawari check](projects/05_rasterio_crop_monitor) | Rasterio, NumPy | tested |
| 06 | [GNSS survey and datum transformations](projects/06_pyproj_gnss_transformer) | PyProj | tested |
| 07 | [Access to record centres](projects/07_network_analysis_access) | NetworkX, GeoPandas | tested |
| 08 | [Mauza geocoder](projects/08_geocoding_mauza_gazetteer) | RapidFuzz | tested |
| 09 | [ArcPy cadastre toolbox](projects/09_arcpy_cadastre_toolbox) | ArcPy, geodatabase topology | syntax-checked (needs ArcGIS Pro) |
| 10 | [LRMIS parcel database](projects/10_postgis_lrmis_db) | PostgreSQL 16, PostGIS 3.4, PL/pgSQL | tested |
| 11 | [SQL Server spatial model](projects/11_sqlserver_spatial) | T-SQL | untested (no SQL Server in CI) |
| 12 | [Oracle Spatial model](projects/12_oracle_spatial) | SDO_GEOMETRY, PL/SQL | untested (no Oracle in CI) |
| 13 | [OGC services](projects/13_ogc_services_mapserver_geoserver) | MapServer 8, MapProxy, GeoServer REST | MapServer + MapProxy tested; GeoServer untested |
| 14 | [Parcel REST API](projects/14_fastapi_parcel_api) | FastAPI, PostGIS | tested |
| 15 | [Parcel API in C#](projects/15_dotnet_parcel_api) | ASP.NET Core 8, NetTopologySuite | tested; Npgsql + NetTopologySuite variant builds in CI |
| 16 | [Citizen parcel finder](projects/16_leaflet_citizen_viewer) | Leaflet | browser-tested |
| 17 | [UTM survey and digitising](projects/17_openlayers_utm_survey) | OpenLayers, proj4 | browser-tested |
| 18 | [3D crop analytics](projects/18_maplibre_crop_analytics) | MapLibre GL (Mapbox GL JS API) | browser-tested |
| 19 | [Cadastre viewer](projects/19_arcgis_maps_sdk_viewer) | ArcGIS Maps SDK for JS 4.31 | untested (SDK CDN unreachable in CI) |
| A | [**Cadastral QA pipeline**](flagships/cadastral_qa_pipeline) | GDAL → Fiona → GeoPandas → Shapely → Rasterio → PostGIS → HTML report | tested |
| B | [**LRMIS parcel platform**](flagships/lrmis_parcel_platform) | PostGIS + FastAPI + Leaflet, full intiqal workflow | tested (API and browser) |

"Untested" means the code is complete but the build environment could not run that product. Each such project says so at the top of its README.

## The shared dataset

`data/make_dataset.py` builds everything deterministically: one mauza (hadbast 421) of 4 murabbas × 25 killas, 132 khasras, 66 khewats, 148 owners with shares, mutation history, a 0.5 m orthophoto, a 1 m 4-band (B, G, R, NIR) reflectance image, roads and facilities, GNSS corner survey, a gazetteer of 50 mauzas, messy citizen addresses, and the same parcels as a contractor delivery in Shapefile (missing `.prj`), GeoJSON, KML and CSV-WKT. Eight errors are planted on purpose (`qa_answer_key.json`): overlap, gap, bow-tie, duplicate khasra, unlinked parcel and three record-area mismatches. The GeoPandas, PostGIS, .NET and ArcPy projects all find the same ones.

## Run it

```bash
# Python projects (Ubuntu 24.04 or similar)
sudo apt-get install gdal-bin libgdal-dev mapserver-bin cgi-mapserver
pip install -r requirements.txt setuptools wheel && pip install --no-build-isolation "GDAL==$(gdal-config --version)"
export PG_DSN="dbname=lrmis user=gis password=gis host=localhost"     # any PostGIS 3 database
pytest -q projects flagships

# .NET
dotnet run --project projects/15_dotnet_parcel_api/checks/ParcelApi.Checks

# Web maps
python -m http.server 8000      # then open http://localhost:8000/

# Streamlit app (all projects in one site)
streamlit run streamlit_app.py
pytest -q tests                 # renders every page and clicks its buttons

# Whole stack in containers: Streamlit on :8501, platform on :8000, MapServer on :8081, .NET API on :8082
docker compose up --build
```

**GitHub Pages:** in the repository's Settings → Pages, choose "Deploy from a branch", `main`, `/ (root)`. The web maps then run at `https://safdar404.github.io/geoplratest/`.

## Repository layout

```
streamlit_app.py, gisapp/   the Streamlit app (one page per project); tests/ checks every page
data/          shared synthetic dataset + generators (make_dataset.py, make_web_assets.py)
projects/      01-19, one per tool or library, each with README and tests
flagships/     A cadastral QA pipeline, B LRMIS parcel platform
docker/        Dockerfiles and MapServer config for docker-compose.yml
tools/         build_standalone.py: single-file web pages with embedded data
.github/       GitHub Actions CI          azure-pipelines.yml   Azure DevOps CI
```
