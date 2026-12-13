SET search_path = lrmis, public;

-- Mutation workflow as stored procedures:
--   open_intiqal -> draft_split / transfer_share -> run_mutation_qa -> approve_intiqal

CREATE OR REPLACE FUNCTION open_intiqal(p_mauza int, p_khasra text, p_type text, p_user text)
RETURNS int LANGUAGE plpgsql AS $$
DECLARE v_id bigint; v_no int;
BEGIN
  SELECT parcel_id INTO v_id FROM parcel
  WHERE mauza_id = p_mauza AND khasra_no = p_khasra AND valid_to IS NULL
  FOR UPDATE NOWAIT;                                   -- a second officer gets an error at once, not a wait
  IF v_id IS NULL THEN RAISE EXCEPTION 'no current parcel % in mauza %', p_khasra, p_mauza; END IF;
  IF EXISTS (SELECT 1 FROM mutation WHERE parcel_id = v_id AND status IN ('open', 'qa_passed', 'qa_failed')) THEN
    RAISE EXCEPTION 'parcel % already has an open intiqal', p_khasra;
  END IF;
  INSERT INTO mutation(mauza_id, type, parcel_id, opened_by) VALUES (p_mauza, p_type, v_id, p_user)
  RETURNING intiqal_no INTO v_no;
  INSERT INTO audit_log(action, table_name, row_id, after, user_name)
  VALUES ('open_intiqal', 'mutation', v_no, jsonb_build_object('khasra_no', p_khasra, 'type', p_type), p_user);
  RETURN v_no;
END $$;

CREATE OR REPLACE FUNCTION next_khasra(p_mauza int, p_khasra text, p_n int) RETURNS text[] LANGUAGE sql STABLE AS $$
  -- 41//7 -> 41//7/1, 41//7/2 ; if /1,/2 exist (even retired) -> /3, /4
  WITH base AS (SELECT split_part(p_khasra, '//', 1) || '//' || split_part(split_part(p_khasra, '//', 2), '/', 1) AS k),
       used AS (SELECT max(split_part(khasra_no, '/', 4)::int) AS m FROM parcel, base
                WHERE mauza_id = p_mauza AND khasra_no LIKE base.k || '/%')
  SELECT array_agg(base.k || '/' || (coalesce(used.m, 0) + g)) FROM base, used, generate_series(1, p_n) g;
$$;

CREATE OR REPLACE FUNCTION draft_split(p_intiqal int, p_share float, p_part2_khewat int DEFAULT NULL)
RETURNS TABLE(part_no int, khasra_no text, area_m2 numeric) LANGUAGE plpgsql AS $$
-- Cut across the longer side; bisection finds the cut so part 1 has p_share of the area (to 0.01 m2)
DECLARE m mutation; p parcel; box box2d; along_x bool; lo float; hi float; mid float;
        cutter geometry; a float; target float; part1 geometry; part2 geometry; nums text[];
BEGIN
  SELECT * INTO m FROM mutation WHERE intiqal_no = p_intiqal AND status = 'open';
  IF m IS NULL THEN RAISE EXCEPTION 'intiqal % is not open', p_intiqal; END IF;
  IF p_share <= 0 OR p_share >= 1 THEN RAISE EXCEPTION 'share must be between 0 and 1'; END IF;
  SELECT * INTO p FROM parcel WHERE parcel_id = m.parcel_id;
  IF NOT ST_IsValid(p.geom) THEN RAISE EXCEPTION 'repair parcel % before splitting', p.khasra_no; END IF;
  box := ST_Extent(p.geom); along_x := ST_XMax(box) - ST_XMin(box) >= ST_YMax(box) - ST_YMin(box);
  lo := CASE WHEN along_x THEN ST_XMin(box) ELSE ST_YMin(box) END;
  hi := CASE WHEN along_x THEN ST_XMax(box) ELSE ST_YMax(box) END;
  target := ST_Area(p.geom) * p_share;
  FOR i IN 1..60 LOOP
    mid := (lo + hi) / 2;
    cutter := CASE WHEN along_x THEN ST_MakeEnvelope(ST_XMin(box) - 1, ST_YMin(box) - 1, mid, ST_YMax(box) + 1, 32643)
                   ELSE ST_MakeEnvelope(ST_XMin(box) - 1, ST_YMin(box) - 1, ST_XMax(box) + 1, mid, 32643) END;
    a := ST_Area(ST_Intersection(p.geom, cutter));
    EXIT WHEN abs(a - target) < 0.01;
    IF a < target THEN lo := mid; ELSE hi := mid; END IF;
  END LOOP;
  part1 := ST_Normalize(ST_Intersection(p.geom, cutter));
  part2 := ST_Normalize(ST_Difference(p.geom, cutter));
  nums := next_khasra(m.mauza_id, p.khasra_no, 2);
  DELETE FROM mutation_part WHERE intiqal_no = p_intiqal;
  INSERT INTO mutation_part VALUES (p_intiqal, 1, nums[1], p.khewat_no, part1),
                                   (p_intiqal, 2, nums[2], coalesce(p_part2_khewat, p.khewat_no), part2);
  UPDATE mutation SET type = 'taqseem' WHERE intiqal_no = p_intiqal;
  RETURN QUERY SELECT mp.part_no, mp.khasra_no, round(ST_Area(mp.geom)::numeric, 2)
               FROM mutation_part mp WHERE mp.intiqal_no = p_intiqal ORDER BY 1;
END $$;

CREATE OR REPLACE FUNCTION run_mutation_qa(p_intiqal int) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE m mutation; p parcel; res jsonb; ok bool; n_parts int;
BEGIN
  SELECT * INTO m FROM mutation WHERE intiqal_no = p_intiqal;
  SELECT * INTO p FROM parcel WHERE parcel_id = m.parcel_id;
  SELECT count(*) INTO n_parts FROM mutation_part WHERE intiqal_no = p_intiqal;
  IF m.type = 'taqseem' THEN
    SELECT jsonb_build_object(
      'parent_open_errors_none', NOT EXISTS (SELECT 1 FROM qa_report(m.mauza_id) q
                                            WHERE q.severity = 'error' AND (q.khasra_no = p.khasra_no
                                                  OR (q.rule = 'overlap' AND q.detail LIKE '%' || p.khasra_no || ' %')
                                                  OR (q.rule = 'gap' AND ST_DWithin(q.geom, p.geom, 1)))),
      'parts_valid',        bool_and(ST_IsValid(mp.geom) AND ST_GeometryType(mp.geom) = 'ST_Polygon'),
      'area_conserved',     abs(sum(ST_Area(mp.geom)) - ST_Area(p.geom)) / ST_Area(p.geom) < 0.001,
      'min_one_marla',      bool_and(ST_Area(mp.geom) >= 505.857 / 20),
      'no_neighbour_overlap', NOT EXISTS (SELECT 1 FROM mutation_part x JOIN parcel n
                                          ON n.valid_to IS NULL AND n.parcel_id <> p.parcel_id AND ST_Intersects(x.geom, n.geom)
                                          WHERE x.intiqal_no = p_intiqal AND ST_IsValid(n.geom)
                                            AND ST_Area(ST_Intersection(x.geom, n.geom)) > 1),
      'numbers_unique',     NOT EXISTS (SELECT 1 FROM mutation_part x JOIN parcel n
                                        ON n.mauza_id = m.mauza_id AND n.khasra_no = x.khasra_no
                                        WHERE x.intiqal_no = p_intiqal))
    INTO res FROM mutation_part mp WHERE mp.intiqal_no = p_intiqal;
    res := res || jsonb_build_object('has_two_parts', n_parts = 2);
  ELSE
    SELECT jsonb_build_object('shares_total_le_1', coalesce(sum(share_num::numeric / share_den), 0) <= 1.000001)
    INTO res FROM khewat_owner WHERE mauza_id = m.mauza_id AND khewat_no = p.khewat_no AND valid_to IS NULL;
  END IF;
  SELECT bool_and(value::bool) INTO ok FROM jsonb_each_text(res);
  UPDATE mutation SET qa_result = res, status = CASE WHEN ok THEN 'qa_passed' ELSE 'qa_failed' END
  WHERE intiqal_no = p_intiqal;
  RETURN res;
END $$;

CREATE OR REPLACE FUNCTION approve_intiqal(p_intiqal int, p_officer text) RETURNS text[] LANGUAGE plpgsql AS $$
DECLARE m mutation; out text[];
BEGIN
  SELECT * INTO m FROM mutation WHERE intiqal_no = p_intiqal FOR UPDATE;
  IF m.status <> 'qa_passed' THEN RAISE EXCEPTION 'intiqal % cannot be approved: status %', p_intiqal, m.status; END IF;
  IF m.opened_by = p_officer THEN RAISE EXCEPTION 'the officer who opened an intiqal cannot approve it'; END IF;
  PERFORM set_config('lrmis.user', p_officer, true);
  IF m.type = 'taqseem' THEN
    UPDATE parcel SET valid_to = current_date WHERE parcel_id = m.parcel_id;
    INSERT INTO parcel(mauza_id, khasra_no, murabba, killa, land_use, khewat_no, record_area_m2, geom,
                       valid_from, parent_id, intiqal_no)
    SELECT p.mauza_id, x.khasra_no, p.murabba, p.killa, p.land_use, x.khewat_no, round(ST_Area(x.geom)::numeric, 2),
           x.geom, current_date, p.parcel_id, p_intiqal
    FROM mutation_part x JOIN parcel p ON p.parcel_id = m.parcel_id WHERE x.intiqal_no = p_intiqal;
    SELECT array_agg(khasra_no ORDER BY part_no) INTO out FROM mutation_part WHERE intiqal_no = p_intiqal;
  END IF;
  UPDATE mutation SET status = 'approved', approved_by = p_officer, approved_at = now() WHERE intiqal_no = p_intiqal;
  RETURN out;
END $$;

CREATE OR REPLACE FUNCTION transfer_share(p_intiqal int, p_seller int, p_buyer text, p_parentage text)
RETURNS int LANGUAGE plpgsql AS $$
-- Bay (sale): the seller's whole share in the khewat moves to the buyer, in one transaction
DECLARE m mutation; p parcel; s khewat_owner; v_buyer int;
BEGIN
  SELECT * INTO m FROM mutation WHERE intiqal_no = p_intiqal AND status = 'open';
  SELECT * INTO p FROM parcel WHERE parcel_id = m.parcel_id;
  SELECT * INTO s FROM khewat_owner WHERE mauza_id = p.mauza_id AND khewat_no = p.khewat_no
                                     AND owner_id = p_seller AND valid_to IS NULL;
  IF s IS NULL THEN RAISE EXCEPTION 'owner % holds no share in khewat %', p_seller, p.khewat_no; END IF;
  UPDATE khewat_owner SET valid_to = current_date
  WHERE mauza_id = p.mauza_id AND khewat_no = p.khewat_no AND owner_id = p_seller AND valid_to IS NULL;
  INSERT INTO owner(name, parentage) VALUES (p_buyer, p_parentage) RETURNING owner_id INTO v_buyer;
  INSERT INTO khewat_owner(mauza_id, khewat_no, owner_id, share_num, share_den)
  VALUES (p.mauza_id, p.khewat_no, v_buyer, s.share_num, s.share_den);
  UPDATE mutation SET type = 'bay' WHERE intiqal_no = p_intiqal;
  RETURN v_buyer;
END $$;

-- Lookups used by the API and web apps
CREATE OR REPLACE FUNCTION parcel_at(p_e float, p_n float)
RETURNS TABLE(khasra_no text, khewat_no int, mauza text) LANGUAGE sql STABLE AS $$
  SELECT p.khasra_no, p.khewat_no, m.name FROM parcel p JOIN mauza m USING (mauza_id)
  WHERE p.valid_to IS NULL AND ST_Intersects(p.geom, ST_SetSRID(ST_Point(p_e, p_n), 32643));
$$;

CREATE OR REPLACE FUNCTION parcel_history(p_mauza int, p_killa_prefix text)
RETURNS TABLE(khasra_no text, valid_from date, valid_to date, area_m2 numeric, intiqal_no int, parent text)
LANGUAGE sql STABLE AS $$
  SELECT p.khasra_no, p.valid_from, p.valid_to, round(ST_Area(p.geom)::numeric, 1), p.intiqal_no, pp.khasra_no
  FROM parcel p LEFT JOIN parcel pp ON pp.parcel_id = p.parent_id
  WHERE p.mauza_id = p_mauza AND (p.khasra_no = p_killa_prefix OR p.khasra_no LIKE p_killa_prefix || '/%')
  ORDER BY p.valid_from, p.khasra_no;
$$;

-- Pin the search path of every lrmis function: callers need no SET, and a malicious
-- object in another schema cannot hijack a name (standard hardening for SECURITY-sensitive code)
DO $$
DECLARE f record;
BEGIN
  FOR f IN SELECT p.oid::regprocedure AS sig FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
           WHERE n.nspname = 'lrmis' LOOP
    EXECUTE format('ALTER FUNCTION %s SET search_path = lrmis, public', f.sig);
  END LOOP;
END $$;
