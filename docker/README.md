# Containers and cloud deployment

`docker compose up --build` (from the repository root) starts the whole stack:

| Service | Image | Port | What |
| --- | --- | --- | --- |
| db | `postgis/postgis:16-3.4` | 5432 | PostGIS with a named volume |
| loader | `docker/loader.Dockerfile` (GDAL base) | – | one-shot: schema, triggers, procedures, demo data (project 10) |
| platform | `docker/platform.Dockerfile` | 8000 | flagship B: FastAPI + Leaflet app, runs as `nobody` |
| mapserver | `camptocamp/mapserver:8.0` | 8081 | WMS/WFS from PostGIS (project 13 mapfile, read-only mount) |
| dotnet-api | `docker/dotnet.Dockerfile` (multi-stage SDK → ASP.NET runtime) | 8082 | C# parcel API (project 15), runs as `app` |

Untested here: the build environment could not pull container images. `docker compose config` validates the file in CI.

## Deploying to Azure

| Piece | Azure service |
| --- | --- |
| PostGIS | Azure Database for PostgreSQL – Flexible Server, with the `postgis` extension allow-listed (`azure.extensions`) |
| Streamlit app, platform and .NET API | Azure Container Apps or App Service for Containers (Streamlit on port 8501), images in Azure Container Registry |
| MapServer / GeoServer | Azure Container Apps (internal ingress), tiles cached in Azure Blob Storage |
| Orthophotos | Blob Storage as Cloud Optimized GeoTIFFs (project 03 writes them) |
| Secrets | Azure Key Vault referenced by the apps; no passwords in images or compose files |
| CI/CD | `azure-pipelines.yml`: test stage, then Docker@2 build and push to ACR |

## Deploying to AWS

| Piece | AWS service |
| --- | --- |
| PostGIS | Amazon RDS for PostgreSQL (PostGIS supported as an extension) |
| Containers | ECS on Fargate behind an Application Load Balancer, or App Runner for the Streamlit app alone (port 8501); images in ECR |
| Orthophotos | S3 with Cloud Optimized GeoTIFFs, read over HTTP range requests |
| Secrets | AWS Secrets Manager |

For land records, check data-residency rules first: production data may have to stay in a government data centre, with the cloud used for backups, disaster recovery or public read-only services.
