# Test-GeoStack: the Streamlit app with every project, plus MapServer for the live OGC page.
#   docker build -f docker/streamlit.Dockerfile -t test-geostack .
#   docker run -p 8501:8501 test-geostack                       # without a database
#   docker compose up streamlit                                 # with PostGIS:  http://localhost:8501
FROM python:3.12-slim-bookworm

# MapServer CGI (WMS/WFS page) and the fonts its labels use; GDAL/PROJ come inside the pyogrio/rasterio/fiona wheels
RUN apt-get update \
 && apt-get install -y --no-install-recommends cgi-mapserver fonts-dejavu-core curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY streamlit_app.py .
COPY .streamlit .streamlit
COPY gisapp gisapp
COPY projects projects
COPY flagships flagships
COPY tools tools
COPY data data
COPY docker-compose.yml azure-pipelines.yml ./
COPY .github .github
COPY docker docker

# Run as an unprivileged user; MapProxy tile cache and app temp files go to writable folders
RUN useradd --create-home --uid 10001 app \
 && mkdir -p projects/13_ogc_services_mapserver_geoserver/out && chown -R app:app projects/13_ogc_services_mapserver_geoserver/out
USER app

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s CMD curl -fs http://localhost:8501/_stcore/health || exit 1
CMD ["streamlit", "run", "streamlit_app.py", "--server.port=8501", "--server.address=0.0.0.0"]
