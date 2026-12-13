-- Query optimisation demo: why the spatial index and the partial index matter.
-- Builds ~330,000 parcels (the demo mauza copied 2,500 times across the district grid).
-- Run with: psql -f sql/bench_indexes.sql   (takes a few seconds)
DROP SCHEMA IF EXISTS bench CASCADE;
CREATE SCHEMA bench;
CREATE TABLE bench.parcel AS
SELECT row_number() OVER () AS parcel_id, p.khasra_no, (g.i * 50 + g.j) AS mauza_id,
       ST_Translate(p.geom, g.i * 700, g.j * 650) AS geom,
       CASE WHEN random() < 0.3 THEN DATE '2020-01-01' END AS valid_to      -- 30% retired versions
FROM lrmis.parcel p, generate_series(0, 49) i(i), generate_series(0, 49) j(j)
CROSS JOIN LATERAL (SELECT i.i, j.j) g;
ANALYZE bench.parcel;

\echo '--- 1. point lookup WITHOUT a spatial index (sequential scan)'
EXPLAIN (ANALYZE, COSTS OFF, TIMING ON, SUMMARY ON)
SELECT khasra_no FROM bench.parcel
WHERE valid_to IS NULL AND ST_Intersects(geom, ST_SetSRID(ST_Point(445500, 3510000), 32643));

CREATE INDEX ON bench.parcel USING gist (geom) WHERE valid_to IS NULL;   -- partial GiST: current parcels only
ANALYZE bench.parcel;

\echo '--- 2. same lookup WITH a partial GiST index'
EXPLAIN (ANALYZE, COSTS OFF, TIMING ON, SUMMARY ON)
SELECT khasra_no FROM bench.parcel
WHERE valid_to IS NULL AND ST_Intersects(geom, ST_SetSRID(ST_Point(445500, 3510000), 32643));

\echo '--- 3. index-friendly vs index-hostile distance filter'
EXPLAIN (ANALYZE, COSTS OFF, SUMMARY ON)
SELECT count(*) FROM bench.parcel WHERE valid_to IS NULL
  AND ST_DWithin(geom, ST_SetSRID(ST_Point(445500, 3510000), 32643), 200);       -- uses the index
EXPLAIN (ANALYZE, COSTS OFF, SUMMARY ON)
SELECT count(*) FROM bench.parcel WHERE valid_to IS NULL
  AND ST_Distance(geom, ST_SetSRID(ST_Point(445500, 3510000), 32643)) < 200;     -- cannot use it
