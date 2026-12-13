# 14 · FastAPI: parcel REST API

A versioned REST API over the PostGIS LRMIS database (project 10). It returns GeoJSON for web maps and exposes the mutation workflow with role checks. Interactive OpenAPI (Swagger) docs are at `/docs`.

| Endpoint | Method | Returns |
| --- | --- | --- |
| `/api/v1/mauza/{mauza}/parcels?bbox=&crs=` | GET | Current parcels as GeoJSON (EPSG:4326 or 32643), optional bbox |
| `/api/v1/mauza/{mauza}/parcels/{khasra}` | GET | One parcel with khewat owners, shares and history |
| `/api/v1/locate?e=&n=` | GET | Parcel under a UTM point |
| `/api/v1/mauza/{mauza}/qa` | GET | Topology and record QA report |
| `/api/v1/mutations` | POST | Open an intiqal (201); 409 if already open, 423 if locked |
| `/api/v1/mutations/{no}/split` · `/sale` | POST | Draft a partition, or transfer a seller's share |
| `/api/v1/mutations/{no}/qa` | POST | Mutation QA checks |
| `/api/v1/mutations/{no}/approve` | POST | Officer approval; 409 until QA has passed |

Security model (demo): an `X-API-Key` maps to a role. A **patwari** opens and drafts; an **officer** approves; reads are public. The database independently refuses approval by the person who opened the intiqal, so the rule holds even if the API is bypassed. Production would use Active Directory or OAuth2 tokens.

```bash
pip install fastapi uvicorn "psycopg[binary]"
PG_DSN="dbname=lrmis user=gis password=gis host=localhost" uvicorn app.main:app --reload
curl -X POST localhost:8000/api/v1/mutations -H "X-API-Key: patwari-demo-key" -H "Content-Type: application/json" -d '{"mauza":421,"khasra_no":"41//8"}'
pytest tests/
```

**Skills shown:** REST API design, FastAPI, Pydantic validation, OpenAPI, GeoJSON from PostGIS, error mapping (401/403/404/409/422/423), CORS.
