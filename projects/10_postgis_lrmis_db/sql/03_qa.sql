SET search_path = lrmis, public;

-- Topology and record QA as one set-returning function: SELECT * FROM lrmis.qa_report(421);
CREATE OR REPLACE FUNCTION qa_report(p_mauza int, p_tol numeric DEFAULT 0.05)
RETURNS TABLE(rule text, severity text, khasra_no text, detail text, geom geometry)
LANGUAGE sql STABLE AS $$
  WITH cur AS (SELECT * FROM parcel WHERE mauza_id = p_mauza AND valid_to IS NULL)
  -- 1 invalid geometry
  SELECT 'invalid_geometry', 'error', c.khasra_no, ST_IsValidReason(c.geom), c.geom
  FROM cur c WHERE NOT ST_IsValid(c.geom)
  UNION ALL
  -- 2 duplicate khasra numbers
  SELECT 'duplicate_id', 'error', c.khasra_no, count(*) || ' polygons share this khasra', ST_Collect(c.geom)
  FROM cur c GROUP BY c.khasra_no HAVING count(*) > 1
  UNION ALL
  -- 3 no link to the register
  SELECT 'no_record_link', 'error', c.khasra_no, 'khewat ' || coalesce(c.khewat_no::text, 'NULL') || ' not in register', c.geom
  FROM cur c LEFT JOIN khewat k ON k.mauza_id = c.mauza_id AND k.khewat_no = c.khewat_no
  WHERE k.khewat_no IS NULL
  UNION ALL
  -- 4 overlaps above 5 m2 (ST_Intersects uses the GiST index; area test only on candidates)
  SELECT 'overlap', 'error', a.khasra_no,
         'overlaps ' || b.khasra_no || ' by ' || round(ST_Area(ST_Intersection(a.geom, b.geom))::numeric) || ' m2',
         ST_Intersection(a.geom, b.geom)
  FROM cur a JOIN cur b ON a.parcel_id < b.parcel_id AND ST_Intersects(a.geom, b.geom)
  WHERE ST_IsValid(a.geom) AND ST_IsValid(b.geom) AND ST_Area(ST_Intersection(a.geom, b.geom)) > 5
  UNION ALL
  -- 5 gaps above 12 m2 inside the mauza boundary (invalid parcels count by their hull)
  SELECT 'gap', 'error', NULL, round(ST_Area(g.geom)::numeric) || ' m2 unassigned', g.geom
  FROM (SELECT (ST_Dump(ST_Difference(m.geom,
               ST_Union(CASE WHEN ST_IsValid(c.geom) THEN c.geom ELSE ST_ConvexHull(c.geom) END)))).geom AS geom
        FROM mauza m JOIN cur c USING (mauza_id) WHERE m.mauza_id = p_mauza GROUP BY m.geom) g
  WHERE ST_Area(g.geom) > 12
  UNION ALL
  -- 6 map area vs register area
  SELECT 'area_mismatch', 'warning', c.khasra_no,
         'map ' || round(ST_Area(c.geom)::numeric) || ' vs record ' || round(c.record_area_m2) || ' m2 ('
           || CASE WHEN ST_Area(c.geom) > c.record_area_m2 THEN '+' ELSE '' END
           || round((100 * (ST_Area(c.geom) - c.record_area_m2) / c.record_area_m2)::numeric, 1) || '%)',
         c.geom
  FROM cur c
  WHERE ST_IsValid(c.geom) AND c.record_area_m2 > 0
    AND abs(ST_Area(c.geom) - c.record_area_m2) / c.record_area_m2 > p_tol;
$$;

-- Fix-up helpers a QA officer can run (logged by the audit trigger)
CREATE OR REPLACE FUNCTION fix_invalid(p_mauza int) RETURNS int LANGUAGE plpgsql AS $$
DECLARE n int;
BEGIN
  PERFORM set_config('lrmis.allow_geom_fix', 'on', true);       -- this transaction only
  UPDATE parcel SET geom = ST_ConvexHull(geom)
  WHERE mauza_id = p_mauza AND valid_to IS NULL AND NOT ST_IsValid(geom)
    AND ST_GeometryType(ST_MakeValid(geom)) <> 'ST_Polygon';     -- bow-tie: hull is the intended field
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n;
END $$;

CREATE OR REPLACE FUNCTION snap_parcels(p_mauza int, p_tol float DEFAULT 5) RETURNS int LANGUAGE plpgsql AS $$
-- Move vertices that no neighbour shares onto the nearest neighbour vertex within p_tol metres
DECLARE n int := 0; r record; snapped geometry;
BEGIN
  PERFORM set_config('lrmis.allow_geom_fix', 'on', true);
  FOR r IN
    SELECT c.parcel_id, c.geom FROM parcel c
    WHERE c.mauza_id = p_mauza AND c.valid_to IS NULL AND ST_IsValid(c.geom)
      AND EXISTS (SELECT 1 FROM ST_DumpPoints(c.geom) v
                  WHERE NOT EXISTS (SELECT 1 FROM parcel o, ST_DumpPoints(o.geom) ov
                                    WHERE o.parcel_id <> c.parcel_id AND o.valid_to IS NULL
                                      AND o.geom && ST_Expand(c.geom, p_tol) AND ST_Equals(ov.geom, v.geom)))
  LOOP
    SELECT ST_SetSRID(ST_MakePolygon(ST_MakeLine(array_agg(
             COALESCE((SELECT ov.geom FROM parcel o, ST_DumpPoints(o.geom) ov
                       WHERE o.parcel_id <> r.parcel_id AND o.valid_to IS NULL AND o.geom && ST_Expand(r.geom, p_tol)
                         AND ST_DWithin(ov.geom, v.geom, p_tol)
                         AND NOT EXISTS (SELECT 1 FROM parcel o2, ST_DumpPoints(o2.geom) ov2
                                         WHERE o2.parcel_id <> r.parcel_id AND o2.valid_to IS NULL
                                           AND ST_Equals(ov2.geom, v.geom))
                       ORDER BY ST_Distance(ov.geom, v.geom) LIMIT 1), v.geom)
             ORDER BY v.path))), 32643)
    INTO snapped
    FROM ST_DumpPoints(ST_ExteriorRing(r.geom)) v;
    IF NOT ST_Equals(snapped, r.geom) THEN
      UPDATE parcel SET geom = snapped WHERE parcel_id = r.parcel_id;
      n := n + 1;
    END IF;
  END LOOP;
  RETURN n;
END $$;
