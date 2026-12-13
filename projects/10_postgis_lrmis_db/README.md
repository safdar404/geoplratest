# 10 · PostGIS: LRMIS parcel database

A parcel-based land record database in PostgreSQL 16 + PostGIS 3.4, where the business rules live in the database, so no application can skip them.

## What is in `sql/`

| File | Contents |
| --- | --- |
| `01_schema.sql` | mauza, khewat, owner, khewat_owner (shares), parcel (versioned with `valid_from`/`valid_to`), mutation, mutation_part, audit_log; GiST, partial GiST and B-tree indexes |
| `02_integrity.sql` | audit trigger (before/after JSON); trigger that forbids editing parcel geometry in place or deleting parcels; deferred constraint trigger: shares in a khewat never exceed 1 |
| `03_qa.sql` | `qa_report(mauza)`: the six QA rules as one SQL function; `fix_invalid()`, `snap_parcels()` |
| `04_mutation.sql` | `open_intiqal` (row lock with `FOR UPDATE NOWAIT`), `draft_split` (exact-area bisection), `run_mutation_qa`, `approve_intiqal` (four-eyes rule: opener cannot approve), `transfer_share` (bay), `parcel_at`, `parcel_history`; search_path pinned on every function |
| `bench_indexes.sql` | `EXPLAIN ANALYZE` on 330,000 parcels, with and without indexes |

## Run it

```bash
export PG_DSN="dbname=lrmis user=gis password=gis host=localhost"   # any PostGIS 3 database
python load_lrmis.py                 # schema + data (GDAL for geometry, COPY for tables) + QA report
psql "$PG_DSN" -f sql/bench_indexes.sql
pytest tests/                        # skipped automatically if no database is reachable
```

A full mutation in SQL:

```sql
SELECT lrmis.open_intiqal(421, '41//8', 'pending', 'patwari.ali');   -- 2051, parcel locked
SELECT * FROM lrmis.draft_split(2051, 0.4);                          -- 41//8/1 1634.82 m2, 41//8/2 2452.22 m2
SELECT lrmis.run_mutation_qa(2051);                                  -- {"area_conserved": true, ...}
SELECT lrmis.approve_intiqal(2051, 'ac.revenue');                    -- {41//8/1, 41//8/2}
SELECT * FROM lrmis.parcel_history(421, '41//8');                    -- 41//8 retired today, children valid from today
```

## Measured on 330,000 parcels (`bench_indexes.sql`)

| Query | Without index | With partial GiST index |
| --- | --- | --- |
| Which parcel contains this point? | 278 ms (parallel sequential scan) | 0.1 ms (index scan) |
| Parcels within 200 m: `ST_DWithin` vs `ST_Distance < 200` | `ST_DWithin`: 0.1 ms | `ST_Distance`: 244 ms (cannot use the index) |

**Skills shown:** PostgreSQL/PostGIS, schema design for versioned cadastre, PL/pgSQL stored procedures, triggers, spatial indexing, query optimisation, GDAL + COPY bulk loading.
