# Flagship B · LRMIS parcel platform

A record-centre web application over the full stack. Every click is a real API call, and every rule is enforced in the database.

```
Leaflet single-page app  ──HTTP/JSON──>  FastAPI (project 14)  ──SQL──>  PostGIS (project 10)
  map, record, QA, intiqal               roles, GeoJSON,                 versioned parcels, triggers,
  workflow, API log                      error mapping                   QA + mutation procedures
```

| What the user does | What runs |
| --- | --- |
| Tap a parcel | `GET /api/v1/mauza/421/parcels/{khasra}`: owners, shares, killa history |
| Open the QA tab | `lrmis.qa_report(421)` in PostGIS; issues drawn on the map |
| Patwari opens an intiqal | `open_intiqal` locks the row (`FOR UPDATE NOWAIT`); a second attempt gets 409 |
| Draft a taqseem with a slider | `draft_split` bisects to the exact share; the parts are drawn dashed |
| Or record a bay (sale) | `transfer_share` in one transaction; the deferred trigger keeps shares ≤ 1 |
| Run mutation QA | validity, area conservation, overlaps, unique numbers, parent has no open errors |
| Officer approves | `approve_intiqal`: four-eyes rule, parent retired with `valid_to`, children inserted, audit logged |
| API log tab | every request with its HTTP status, so the panel can see the REST layer working |

## Run

```bash
export PG_DSN="dbname=lrmis user=gis password=gis host=localhost"
python ../../projects/10_postgis_lrmis_db/load_lrmis.py     # schema + demo data
uvicorn server:app --port 8000
# open http://localhost:8000/  ·  switch role at the top right: Public, Patwari, Officer
pytest tests/
```

Or the whole stack in containers from the repository root: `docker compose up` (see the root README).

**Skills shown:** full-stack web GIS, REST, role-based workflow, PostGIS business rules, Leaflet, GeoJSON.
