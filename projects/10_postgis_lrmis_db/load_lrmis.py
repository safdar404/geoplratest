"""
Create the LRMIS schema in PostGIS and load the demo mauza.

    export PG_DSN="dbname=lrmis user=gis password=gis host=localhost"
    python load_lrmis.py            # runs sql/01..04, loads parcels with GDAL, tables with COPY
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import psycopg

try:                                   # GDAL's Python bindings: the bulk loader used in production
    from osgeo import gdal
    gdal.UseExceptions()
except ImportError:                    # pip-only hosts (e.g. Streamlit Cloud): load with GeoPandas + psycopg
    gdal = None
HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data" / "mauza_421"
DSN = os.environ.get("PG_DSN", "dbname=lrmis user=gis password=gis host=localhost")


def run_sql(conn) -> None:
    for f in sorted((HERE / "sql").glob("0*.sql")):
        conn.execute(f.read_text())


def stage_with_geopandas(conn) -> None:
    """Same staging tables as the GDAL path, written with GeoPandas + psycopg (WKB geometry)."""
    import geopandas as gpd
    p = gpd.read_file(DATA / "parcels.gpkg", layer="parcel")
    m = gpd.read_file(DATA / "parcels.gpkg", layer="mauza")
    conn.execute("""DROP TABLE IF EXISTS public.stage_parcel, public.stage_mauza;
        CREATE TABLE public.stage_parcel (mauza_id int, khasra_no text, murabba int, killa int, land_use text,
            khewat_no int, record_area_m2 float8, valid_from text, geom geometry(Polygon, 32643));
        CREATE TABLE public.stage_mauza (mauza_id int, hadbast_no int, name text, geom geometry(Polygon, 32643));""")
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO public.stage_parcel VALUES (%s,%s,%s,%s,%s,%s,%s,%s, ST_GeomFromWKB(%s, 32643))",
                        [(int(r.mauza_id), r.khasra_no, int(r.murabba), int(r.killa), r.land_use, int(r.khewat_no),
                          float(r.record_area_m2), r.valid_from, r.geometry.wkb) for r in p.itertuples()])
        cur.executemany("INSERT INTO public.stage_mauza VALUES (%s,%s,%s, ST_GeomFromWKB(%s, 32643))",
                        [(int(r.mauza_id), int(r.hadbast_no), r.name, r.geometry.wkb) for r in m.itertuples()])


def load(conn) -> dict:
    # 1. parcels + mauza into staging tables with GDAL (= ogr2ogr -f PostgreSQL)
    if gdal is not None:
        for layer in ("parcel", "mauza"):
            gdal.VectorTranslate(f"PG:{DSN}", str(DATA / "parcels.gpkg"), layers=[layer], format="PostgreSQL",
                                 layerName=f"stage_{layer}", accessMode="overwrite",
                                 layerCreationOptions=["GEOMETRY_NAME=geom", "SCHEMA=public"])
    else:
        stage_with_geopandas(conn)
    conn.execute("""
        INSERT INTO lrmis.mauza SELECT mauza_id, hadbast_no, name, 'Lahore City', 'Lahore', geom FROM public.stage_mauza;
    """)
    # 2. register tables with COPY (the fast path for bulk loads)
    kh = pd.read_csv(DATA / "khewat.csv")
    with conn.cursor().copy("COPY lrmis.khewat (mauza_id, khewat_no, khatauni_no, cultivation) FROM STDIN") as cp:
        for r in kh.itertuples():
            cp.write_row((421, r.khewat_no, r.khatauni_no, r.cultivation))
    ow = pd.read_csv(DATA / "owner.csv")
    with conn.cursor().copy("COPY lrmis.owner (owner_id, name, parentage) FROM STDIN") as cp:
        for r in ow.itertuples():
            cp.write_row((r.owner_id, r.name, r.parentage))
    conn.execute("SELECT setval('lrmis.owner_owner_id_seq', (SELECT max(owner_id) FROM lrmis.owner))")
    ko = pd.read_csv(DATA / "khewat_owner.csv")
    with conn.cursor().copy("COPY lrmis.khewat_owner (mauza_id, khewat_no, owner_id, share_num, share_den, valid_from) FROM STDIN") as cp:
        for r in ko.itertuples():
            cp.write_row((421, r.khewat_no, r.owner_id, r.share_num, r.share_den, "2019-06-30"))
    conn.execute("""
        INSERT INTO lrmis.parcel (mauza_id, khasra_no, murabba, killa, land_use, khewat_no, record_area_m2, geom, valid_from)
        SELECT mauza_id, khasra_no, murabba, killa, land_use, khewat_no, record_area_m2,
               ST_Force2D(geom), valid_from::date FROM public.stage_parcel;
        DROP TABLE public.stage_parcel, public.stage_mauza;
        ANALYZE lrmis.parcel;
    """)
    return {t: conn.execute(f"SELECT count(*) FROM lrmis.{t}").fetchone()[0]
            for t in ("parcel", "khewat", "owner", "khewat_owner")}


def main() -> None:
    with psycopg.connect(DSN, autocommit=True) as conn:
        run_sql(conn)
        print("loaded:", load(conn))
        for row in conn.execute("SELECT rule, severity, khasra_no, detail FROM lrmis.qa_report(421)"):
            print(row)


if __name__ == "__main__":
    main()
