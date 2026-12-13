# One-shot job: create the LRMIS schema in PostGIS and load the demo mauza (project 10)
FROM ghcr.io/osgeo/gdal:ubuntu-small-3.8.4
RUN apt-get update && apt-get install -y --no-install-recommends python3-pip && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir --break-system-packages "psycopg[binary]~=3.3" "pandas~=2.2"
WORKDIR /app
COPY projects/10_postgis_lrmis_db projects/10_postgis_lrmis_db
COPY data/mauza_421 data/mauza_421
ENV PG_DSN="dbname=lrmis user=gis password=gis host=db"
CMD ["python3", "projects/10_postgis_lrmis_db/load_lrmis.py"]
