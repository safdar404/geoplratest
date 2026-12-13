"""Integration tests: need a PostGIS database (PG_DSN). Skipped when none is reachable."""
import json
import os
import sys
from pathlib import Path

import psycopg
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import load_lrmis  # noqa: E402

DSN = os.environ.get("PG_DSN", load_lrmis.DSN)


@pytest.fixture(scope="module")
def db():
    try:
        conn = psycopg.connect(DSN, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("no PostGIS database reachable at PG_DSN")
    load_lrmis.run_sql(conn)
    load_lrmis.load(conn)
    yield conn
    conn.close()


def q(db, sql, *args):
    return db.execute(sql, args).fetchall()


def test_sql_qa_finds_planted_errors(db):
    key = json.loads((load_lrmis.DATA / "qa_answer_key.json").read_text())
    rows = q(db, "SELECT rule, khasra_no, detail FROM lrmis.qa_report(421)")
    rules = {r[0] for r in rows}
    assert {"invalid_geometry", "duplicate_id", "no_record_link", "overlap", "gap", "area_mismatch"} <= rules
    for k in key:
        if k["error"] in ("invalid_geometry", "duplicate_id", "no_record_link", "area_mismatch"):
            assert (k["error"], k["khasra_no"]) in {(r[0], r[1]) for r in rows}, k


def test_fixes_clear_topology_errors(db):
    assert q(db, "SELECT lrmis.fix_invalid(421)")[0][0] == 1
    assert q(db, "SELECT lrmis.snap_parcels(421)")[0][0] >= 1
    left = {r[0] for r in q(db, "SELECT rule FROM lrmis.qa_report(421)")}
    assert not left & {"invalid_geometry", "overlap", "gap"}


def test_partition_workflow_keeps_history(db):
    no = q(db, "SELECT lrmis.open_intiqal(421, '41//8', 'pending', 'patwari.ali')")[0][0]
    parts = q(db, "SELECT * FROM lrmis.draft_split(%s, 0.25)", no)
    assert abs(float(parts[0][2]) / (float(parts[0][2]) + float(parts[1][2])) - 0.25) < 1e-4
    res = q(db, "SELECT lrmis.run_mutation_qa(%s)", no)[0][0]
    assert all(res.values()), res
    with pytest.raises(psycopg.errors.RaiseException):          # four-eyes rule
        q(db, "SELECT lrmis.approve_intiqal(%s, 'patwari.ali')", no)
    assert q(db, "SELECT lrmis.approve_intiqal(%s, 'ac.revenue')", no)[0][0] == ["41//8/1", "41//8/2"]
    hist = q(db, "SELECT khasra_no, valid_to FROM lrmis.parcel_history(421, '41//8')")
    assert hist[0][0] == "41//8" and hist[0][1] is not None and len(hist) == 3


def test_geometry_cannot_be_edited_in_place(db):
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("UPDATE lrmis.parcel SET geom = ST_Translate(geom, 1, 0) WHERE khasra_no = '41//9'")
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("DELETE FROM lrmis.parcel WHERE khasra_no = '41//9'")


def test_sale_moves_share_and_keeps_total(db):
    kh, owner = q(db, """SELECT p.khewat_no, ko.owner_id FROM lrmis.parcel p JOIN lrmis.khewat_owner ko
                         USING (mauza_id, khewat_no) WHERE p.khasra_no = '41//9' AND p.valid_to IS NULL
                         AND ko.valid_to IS NULL LIMIT 1""")[0]
    before = q(db, "SELECT sum(share_num::numeric/share_den) FROM lrmis.khewat_owner WHERE khewat_no=%s AND valid_to IS NULL", kh)[0][0]
    with db.transaction():
        no = q(db, "SELECT lrmis.open_intiqal(421, '41//9', 'bay', 'patwari.ali')")[0][0]
        q(db, "SELECT lrmis.transfer_share(%s, %s, 'Ahmad Raza', 's/o Mukhtar Ahmad')", no, owner)
    after = q(db, "SELECT sum(share_num::numeric/share_den) FROM lrmis.khewat_owner WHERE khewat_no=%s AND valid_to IS NULL", kh)[0][0]
    assert before == after
    assert q(db, "SELECT count(*) FROM lrmis.audit_log WHERE table_name = 'khewat_owner' AND action = 'insert' AND after->>'owner_id' IS NOT NULL")[0][0] > 0


def test_parcel_at_point(db):
    e, n = q(db, "SELECT ST_X(ST_PointOnSurface(geom)), ST_Y(ST_PointOnSurface(geom)) FROM lrmis.parcel WHERE khasra_no='41//9' AND valid_to IS NULL")[0]
    assert q(db, "SELECT khasra_no FROM lrmis.parcel_at(%s, %s)", e, n)[0][0] == "41//9"
