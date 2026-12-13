import time

import pandas as pd
import streamlit as st

from gisapp.common import ROOT, database_ok, page_header, pg_dsn, status
from gisapp.share import task_actions

page_header("LRMIS spatial database", "Project 10", "PostgreSQL 16, PostGIS 3, PL/pgSQL, psycopg 3")
dsn = pg_dsn()
ok, msg = database_ok(dsn)
SQL = ROOT / "projects" / "10_postgis_lrmis_db" / "sql"

if not ok:
    status("info", f"{msg} This page runs live against PostGIS when the app is started with Docker "
                   "(`docker compose up streamlit`) or when a `PG_DSN` secret points to a PostGIS database. "
                   "The SQL it runs is shown below.")
    for f in ("01_schema.sql", "02_integrity.sql", "03_qa.sql", "04_mutation.sql"):
        with st.expander(f):
            st.code((SQL / f).read_text(), language="sql")
    st.stop()

import psycopg  # noqa: E402

import load_lrmis  # noqa: E402

status("tested", f"Connected: {msg}. Schema, triggers and procedures are covered by 6 integration tests.")


def q(sql: str, params=None) -> pd.DataFrame:
    with psycopg.connect(dsn, autocommit=True) as c:
        cur = c.execute(sql, params)
        return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description]) if cur.description else pd.DataFrame()


def schema_ready() -> bool:
    return bool(q("SELECT to_regclass('lrmis.parcel') IS NOT NULL AS ok").ok.iloc[0])


c1, c2 = st.columns([1, 3])
if c1.button("Reset database", help="Recreate the lrmis schema and load the demo mauza") or not schema_ready():
    with st.spinner("Creating schema and loading data"):
        with psycopg.connect(dsn, autocommit=True) as c:
            load_lrmis.DSN = dsn
            load_lrmis.run_sql(c)
            counts = load_lrmis.load(c)
    c2.success(f"Loaded {counts}")

counts = q("""SELECT (SELECT count(*) FROM lrmis.parcel WHERE valid_to IS NULL) AS current_parcels,
                     (SELECT count(*) FROM lrmis.parcel WHERE valid_to IS NOT NULL) AS retired_versions,
                     (SELECT count(*) FROM lrmis.mutation) AS intiqals,
                     (SELECT count(*) FROM lrmis.audit_log) AS audit_rows""").iloc[0]
cols = st.columns(4)
for col, (k, v) in zip(cols, counts.items()):
    col.metric(k.replace("_", " ").capitalize(), int(v))

t1, t2, t3, t4, t5 = st.tabs(["QA in SQL", "Intiqal workflow", "Parcel history and audit", "Integrity rules", "Index benchmark"])
with t1:
    st.code("SELECT * FROM lrmis.qa_report(421);", language="sql")
    st.dataframe(q("SELECT rule, khasra_no, detail FROM lrmis.qa_report(421)"), hide_index=True, width="stretch")
    if st.button("Fix invalid geometries and snap slivers (stored procedures)"):
        st.write(q("SELECT lrmis.fix_invalid(421) AS repaired, lrmis.snap_parcels(421, 5) AS snapped"))

with t2:
    st.markdown("`open_intiqal` → `draft_split` → `run_mutation_qa` → `approve_intiqal`: each one transaction, "
                "with row locks, four-eyes approval and audit.")
    current = q("""SELECT khasra_no FROM lrmis.parcel p WHERE valid_to IS NULL AND ST_IsValid(geom)
                   AND NOT EXISTS (SELECT 1 FROM lrmis.mutation m WHERE m.parcel_id = p.parcel_id
                                   AND status IN ('open','qa_passed','qa_failed')) ORDER BY 1""").khasra_no.tolist()
    a, b, c = st.columns(3)
    khasra = a.selectbox("Khasra", current, index=current.index("41//8") if "41//8" in current else 0)
    share = b.slider("Part 1 share", .1, .9, .5, .05)
    officer = c.selectbox("Approving officer", ["officer.ahmed", "patwari.ali (opened it)"])
    if st.button("Run the intiqal", type="primary"):
        steps = []
        try:
            with psycopg.connect(dsn, autocommit=True) as conn:
                no = conn.execute("SELECT lrmis.open_intiqal(421, %s, 'taqseem', 'patwari.ali')", (khasra,)).fetchone()[0]
                steps.append(("open_intiqal", f"intiqal {no} opened by patwari.ali"))
                parts = conn.execute("SELECT * FROM lrmis.draft_split(%s, %s)", (no, share)).fetchall()
                steps.append(("draft_split", ", ".join(f"{k} {a:.2f} m²" for _, k, a in parts)))
                res = conn.execute("SELECT lrmis.run_mutation_qa(%s)", (no,)).fetchone()[0]
                steps.append(("run_mutation_qa", str(res)))
                who = officer.split(" ")[0]
                new = conn.execute("SELECT lrmis.approve_intiqal(%s, %s)", (no, who)).fetchone()[0]
                steps.append(("approve_intiqal", f"approved by {who}: new khasras {new}"))
        except psycopg.Error as e:
            steps.append(("REFUSED by the database", str(e).splitlines()[0]))
        st.session_state["intiqal_run"] = {"khasra": khasra, "share": share, "officer": officer, "steps": steps}
    run = st.session_state.get("intiqal_run")
    if run:
        st.table(pd.DataFrame(run["steps"], columns=["step", "result"]))
        refused = run["steps"][-1][0].startswith("REFUSED")
        task_actions(f"Intiqal (taqseem) of khasra {run['khasra']}",
                     {"khasra": run["khasra"], "part 1 share": f"{run['share']:.0%}", "approver": run["officer"].split(" ")[0],
                      "result": "refused by the database" if refused else "approved"},
                     tables={"Workflow steps": pd.DataFrame(run["steps"], columns=["step", "result"]),
                             "Parcel history": q("SELECT * FROM lrmis.parcel_history(421, %s)", (run["khasra"],))},
                     notes="open_intiqal → draft_split → run_mutation_qa → approve_intiqal, each one transaction in PostGIS "
                           "with row locks, four-eyes approval and an audit trail.", key="intiqal")

with t3:
    prefix = st.text_input("Killa (shows every version)", "41//8")
    st.dataframe(q("SELECT * FROM lrmis.parcel_history(421, %s)", (prefix,)), hide_index=True, width="stretch")
    st.markdown("**Audit log** (written by triggers)")
    st.dataframe(q("SELECT at, user_name, action, table_name, row_id FROM lrmis.audit_log ORDER BY id DESC LIMIT 15"),
                 hide_index=True, width="stretch")

with t4:
    tests = {
        "Edit an approved parcel's geometry": "UPDATE lrmis.parcel SET geom = ST_Buffer(geom, 1) WHERE khasra_no = '41//1' AND valid_to IS NULL",
        "Delete a parcel record": "DELETE FROM lrmis.parcel WHERE khasra_no = '41//1'",
        "Give a khewat shares over 100%": "INSERT INTO lrmis.khewat_owner(mauza_id, khewat_no, owner_id, share_num, share_den) VALUES (421, 1, 1, 1, 1)",
        "Insert a parcel in the wrong CRS": "INSERT INTO lrmis.parcel(mauza_id, khasra_no, murabba, killa, land_use, khewat_no, record_area_m2, geom, valid_from) "
                                            "VALUES (421, '99//1', 99, 1, 'cultivated', 1, 1, ST_GeomFromText('POLYGON((74 31,74.01 31,74.01 31.01,74 31))', 4326), current_date)",
    }
    pick = st.selectbox("Try to break a rule", list(tests))
    st.code(tests[pick], language="sql")
    if st.button("Run it"):
        try:
            with psycopg.connect(dsn) as conn:
                conn.execute(tests[pick])
                conn.rollback()
            st.error("Accepted (unexpected)")
        except psycopg.Error as e:
            st.success(f"Refused by the database: {str(e).splitlines()[0]}")

with t5:
    n = st.select_slider("Copies of the mauza", [100, 400, 900], 400)
    if st.button("Run benchmark"):
        pt = "ST_SetSRID(ST_Point(445500, 3500000), 32643)"
        side = int(n ** .5)
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute("DROP SCHEMA IF EXISTS bench_app CASCADE; CREATE SCHEMA bench_app")
            conn.execute(f"""CREATE TABLE bench_app.parcel AS SELECT p.khasra_no, ST_Translate(p.geom, i * 700, j * 650) AS geom,
                CASE WHEN random() < .3 THEN DATE '2020-01-01' END AS valid_to
                FROM lrmis.parcel p, generate_series(0, {side - 1}) i, generate_series(0, {side - 1}) j; ANALYZE bench_app.parcel""")
            rows = conn.execute("SELECT count(*) FROM bench_app.parcel").fetchone()[0]
            sql = f"SELECT khasra_no FROM bench_app.parcel WHERE valid_to IS NULL AND ST_Intersects(geom, {pt})"

            def timed():
                t = time.perf_counter()
                for _ in range(20):
                    conn.execute(sql).fetchall()
                plan = conn.execute("EXPLAIN " + sql).fetchone()[0]
                return (time.perf_counter() - t) / 20 * 1000, plan

            slow, p1 = timed()
            conn.execute("CREATE INDEX ON bench_app.parcel USING gist (geom) WHERE valid_to IS NULL; ANALYZE bench_app.parcel")
            fast, p2 = timed()
            conn.execute("DROP SCHEMA bench_app CASCADE")
        st.metric(f"Point lookup on {rows:,} parcels", f"{fast:.2f} ms with partial GiST index",
                  f"{slow / fast:.0f}× faster than {slow:.1f} ms", delta_color="normal")
        st.code(f"without index: {p1}\nwith index:    {p2}")
