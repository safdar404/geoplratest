import streamlit as st

from gisapp.common import ROOT, page_header, status

page_header("More code: ArcPy, SQL Server, Oracle, .NET, REST API, DevOps", "Projects 09, 11, 12, 14, 15 and CI",
            "ArcPy, T-SQL, Oracle SDO, C#/.NET 8, FastAPI, GitHub Actions, Azure Pipelines, Docker")
st.markdown("Projects that need licensed software or their own server. Each one says whether it was run.")

P = ROOT / "projects"
items = [
    ("09 ArcPy cadastre toolbox", "untested", "Needs ArcGIS Pro (licensed). Python toolbox: topology QA, parcel split, map series.",
     [(P / "09_arcpy_cadastre_toolbox" / "PLRACadastre.pyt", "python")]),
    ("11 SQL Server spatial", "untested", "Needs SQL Server. Same schema, QA and spatial index in T-SQL.",
     sorted((P / "11_sqlserver_spatial").glob("*.sql"))),
    ("12 Oracle Spatial", "untested", "Needs Oracle Database. SDO_GEOMETRY, USER_SDO_GEOM_METADATA, R-tree index.",
     sorted((P / "12_oracle_spatial").glob("*.sql"))),
    ("14 FastAPI parcel REST API", "tested", "Tested: 9 tests. Role-based keys, GeoJSON in UTM or WGS 84, intiqal endpoints.",
     [(P / "14_fastapi_parcel_api" / "app" / "main.py", "python")]),
    ("15 ASP.NET Core 8 parcel API (C#)", "tested", "Tested: 20 checks pass; also built in GitHub Actions with the Npgsql + NetTopologySuite variant.",
     sorted((P / "15_dotnet_parcel_api" / "src" / "ParcelApi").glob("*.cs"))),
    ("CI/CD: GitHub Actions", "tested", "Runs on every push: Python tests with PostGIS, docker compose config, .NET build.",
     [(ROOT / ".github" / "workflows" / "ci.yml", "yaml")]),
    ("CI/CD: Azure Pipelines", "untested", "Same stages for Azure DevOps (no Azure organisation used here).",
     [(ROOT / "azure-pipelines.yml", "yaml")]),
    ("Docker Compose", "tested", "PostGIS, loader, platform, MapServer, .NET API and this Streamlit app.",
     [(ROOT / "docker-compose.yml", "yaml"), (ROOT / "docker" / "streamlit.Dockerfile", "docker")]),
]
lang = {".sql": "sql", ".cs": "csharp", ".py": "python", ".pyt": "python"}
for title, kind, note, files in items:
    with st.expander(title, expanded=False):
        status(kind, note)
        for f in files:
            f, language = (f if isinstance(f, tuple) else (f, lang.get(f.suffix, "text")))
            if f.exists():
                st.caption(str(f.relative_to(ROOT)))
                st.code(f.read_text(), language=language)
