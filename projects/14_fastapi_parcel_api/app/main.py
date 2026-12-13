"""
Parcel REST API (FastAPI + PostGIS) over the LRMIS database of project 10.

Read endpoints are open; write endpoints need an API key whose role allows the action
(patwari opens and drafts, officer approves): the same separation of duties as the
database's four-eyes rule. OpenAPI docs at /docs.

    PG_DSN="dbname=lrmis user=gis password=gis host=localhost" uvicorn app.main:app --reload
"""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from typing import Literal

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

DSN = os.environ.get("PG_DSN", "dbname=lrmis user=gis password=gis host=localhost")
# Demo keys. In production: Active Directory / OAuth2 tokens, never keys in code.
API_KEYS = json.loads(os.environ.get("API_KEYS", '{"patwari-demo-key": ["patwari", "patwari.ali"], '
                                                 '"officer-demo-key": ["officer", "ac.revenue"]}'))

app = FastAPI(title="PLRA demo parcel API", version="1.0.0",
              description="Synthetic data. Parcels, register, QA and mutations for one demo mauza.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])


@contextmanager
def db():
    with psycopg.connect(DSN, row_factory=dict_row) as conn:
        yield conn


def user(x_api_key: str | None = Header(default=None)) -> tuple[str, str]:
    if not x_api_key or x_api_key not in API_KEYS:
        raise HTTPException(401, "missing or unknown X-API-Key")
    return tuple(API_KEYS[x_api_key])


def need(role: str):
    def check(u=Depends(user)):
        if u[0] != role:
            raise HTTPException(403, f"role '{role}' required")
        return u
    return check


def run(sql: str, *args, one=False):
    """Execute and translate database rule violations into HTTP errors."""
    try:
        with db() as c:
            cur = c.execute(sql, args)
            rows = cur.fetchall() if cur.description else []
            c.commit()
    except psycopg.errors.LockNotAvailable:
        raise HTTPException(423, "parcel is locked by another intiqal")
    except psycopg.errors.RaiseException as e:
        raise HTTPException(409, e.diag.message_primary)
    return (rows[0] if rows else None) if one else rows


FEATURE_SQL = """
SELECT json_build_object('type', 'FeatureCollection', 'features', coalesce(json_agg(json_build_object(
  'type', 'Feature', 'id', p.parcel_id,
  'geometry', ST_AsGeoJSON(ST_Transform(p.geom, %s), 6)::json,
  'properties', json_build_object('khasra_no', p.khasra_no, 'khewat_no', p.khewat_no, 'land_use', p.land_use,
                                  'area_m2', round(ST_Area(p.geom)::numeric, 1), 'record_area_m2', p.record_area_m2,
                                  'valid_from', p.valid_from)) ORDER BY p.khasra_no), '[]')) AS fc
FROM lrmis.parcel p
WHERE p.mauza_id = %s AND p.valid_to IS NULL {extra}
"""


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "parcels": run("SELECT count(*) AS n FROM lrmis.parcel WHERE valid_to IS NULL", one=True)["n"]}


@app.get("/api/v1/mauza/{mauza}/parcels", summary="Current parcels as GeoJSON")
def parcels(mauza: int, crs: int = Query(4326, description="4326 (web maps) or 32643 (UTM 43N)"),
            bbox: str | None = Query(None, description="minx,miny,maxx,maxy in EPSG:32643")):
    if crs not in (4326, 32643):
        raise HTTPException(400, "crs must be 4326 or 32643")
    if bbox:
        try:
            x1, y1, x2, y2 = (float(v) for v in bbox.split(","))
        except ValueError:
            raise HTTPException(400, "bbox must be four numbers")
        return run(FEATURE_SQL.format(extra="AND p.geom && ST_MakeEnvelope(%s,%s,%s,%s,32643)"),
                   crs, mauza, x1, y1, x2, y2, one=True)["fc"]
    return run(FEATURE_SQL.format(extra=""), crs, mauza, one=True)["fc"]


@app.get("/api/v1/mauza/{mauza}/parcels/{khasra:path}", summary="One parcel with its khewat owners")
def parcel(mauza: int, khasra: str):
    p = run("""SELECT p.parcel_id, p.khasra_no, p.khewat_no, p.land_use, p.record_area_m2, p.valid_from,
                      round(ST_Area(p.geom)::numeric, 1) AS area_m2, ST_AsGeoJSON(ST_Transform(p.geom, 4326), 6)::json AS geometry,
                      k.khatauni_no, k.cultivation
               FROM lrmis.parcel p LEFT JOIN lrmis.khewat k USING (mauza_id, khewat_no)
               WHERE p.mauza_id = %s AND p.khasra_no = %s AND p.valid_to IS NULL""", mauza, khasra, one=True)
    if not p:
        raise HTTPException(404, f"no current parcel {khasra}")
    p["owners"] = run("""SELECT o.owner_id, o.name, o.parentage, ko.share_num, ko.share_den,
                                round(%s * ko.share_num / ko.share_den, 1) AS share_m2
                         FROM lrmis.khewat_owner ko JOIN lrmis.owner o USING (owner_id)
                         WHERE ko.mauza_id = %s AND ko.khewat_no = %s AND ko.valid_to IS NULL ORDER BY o.owner_id""",
                      p["area_m2"], mauza, p["khewat_no"])
    p["history"] = run("SELECT * FROM lrmis.parcel_history(%s, %s)", mauza, khasra.split("/")[0] + "//" + khasra.split("//")[1].split("/")[0])
    return p


@app.get("/api/v1/locate", summary="Parcel under a point (reverse geocode)")
def locate(e: float, n: float):
    rows = run("SELECT * FROM lrmis.parcel_at(%s, %s)", e, n)
    if not rows:
        raise HTTPException(404, "no parcel at this point")
    return rows[0]


@app.get("/api/v1/mauza/{mauza}/qa", summary="Topology and record QA report")
def qa(mauza: int):
    return run("SELECT rule, severity, khasra_no, detail, ST_AsGeoJSON(ST_Transform(geom, 4326), 6)::json AS geometry "
               "FROM lrmis.qa_report(%s)", mauza)


class OpenIntiqal(BaseModel):
    mauza: int = 421
    khasra_no: str = Field(pattern=r"^\d{1,4}//\d{1,2}(/\d{1,2})?$")
    type: Literal["taqseem", "bay"] = "taqseem"


class Split(BaseModel):
    share: float = Field(gt=0, lt=1)


class Sale(BaseModel):
    seller_owner_id: int
    buyer_name: str = Field(min_length=3)
    buyer_parentage: str = Field(min_length=3)


@app.post("/api/v1/mutations", status_code=201, summary="Open an intiqal and lock the parcel")
def open_intiqal(body: OpenIntiqal, u=Depends(need("patwari"))):
    no = run("SELECT lrmis.open_intiqal(%s, %s, 'pending', %s) AS no", body.mauza, body.khasra_no, u[1], one=True)["no"]
    return {"intiqal_no": no, "status": "open"}


@app.post("/api/v1/mutations/{no}/split", summary="Draft a partition by area share")
def split(no: int, body: Split, u=Depends(need("patwari"))):
    return run("SELECT part_no, khasra_no, area_m2 FROM lrmis.draft_split(%s, %s)", no, body.share)


@app.post("/api/v1/mutations/{no}/sale", summary="Transfer a seller's share to a buyer")
def sale(no: int, body: Sale, u=Depends(need("patwari"))):
    buyer = run("SELECT lrmis.transfer_share(%s, %s, %s, %s) AS id", no, body.seller_owner_id,
                body.buyer_name, body.buyer_parentage, one=True)["id"]
    return {"buyer_owner_id": buyer}


@app.post("/api/v1/mutations/{no}/qa", summary="Run mutation QA")
def mutation_qa(no: int, u=Depends(user)):
    res = run("SELECT lrmis.run_mutation_qa(%s) AS r", no, one=True)["r"]
    return {"passed": all(res.values()), "checks": res}


@app.post("/api/v1/mutations/{no}/approve", summary="Officer approval: publishes the new parcels")
def approve(no: int, u=Depends(need("officer"))):
    out = run("SELECT lrmis.approve_intiqal(%s, %s) AS k", no, u[1], one=True)["k"]
    return {"intiqal_no": no, "status": "approved", "new_khasras": out}


@app.get("/api/v1/mutations/{no}", summary="Mutation status")
def mutation(no: int):
    m = run("SELECT intiqal_no, type, status, opened_by, approved_by, qa_result FROM lrmis.mutation WHERE intiqal_no=%s", no, one=True)
    if not m:
        raise HTTPException(404, "no such intiqal")
    m["parts"] = run("SELECT part_no, khasra_no, round(ST_Area(geom)::numeric,1) AS area_m2, "
                     "ST_AsGeoJSON(ST_Transform(geom,4326),6)::json AS geometry FROM lrmis.mutation_part WHERE intiqal_no=%s", no)
    return m
