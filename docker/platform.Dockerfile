# LRMIS parcel platform (flagship B): FastAPI API + Leaflet web app
FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi~=0.168" "uvicorn~=0.54" "psycopg[binary]~=3.3"
COPY projects/14_fastapi_parcel_api projects/14_fastapi_parcel_api
COPY flagships/lrmis_parcel_platform flagships/lrmis_parcel_platform
COPY data/mauza_421/web data/mauza_421/web
WORKDIR /app/flagships/lrmis_parcel_platform
ENV PG_DSN="dbname=lrmis user=gis password=gis host=db"
EXPOSE 8000
USER nobody
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
