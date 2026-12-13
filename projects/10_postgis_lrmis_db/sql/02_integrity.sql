SET search_path = lrmis, public;

-- 1. Audit every change to parcels and ownership shares (before/after as JSON)
CREATE OR REPLACE FUNCTION audit_row() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO audit_log(action, table_name, row_id, before, after, user_name)
  VALUES (lower(TG_OP), TG_TABLE_NAME,
          ((CASE WHEN TG_OP = 'DELETE' THEN to_jsonb(OLD) ELSE to_jsonb(NEW) END) ->> 'parcel_id')::bigint,
          CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) - 'geom' END,
          CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) - 'geom' END,
          COALESCE(current_setting('lrmis.user', true), current_user));
  RETURN COALESCE(NEW, OLD);
END $$;

CREATE TRIGGER parcel_audit AFTER INSERT OR UPDATE OR DELETE ON parcel
  FOR EACH ROW EXECUTE FUNCTION audit_row();
CREATE TRIGGER khewat_owner_audit AFTER INSERT OR UPDATE OR DELETE ON khewat_owner
  FOR EACH ROW EXECUTE FUNCTION audit_row();

-- 2. History is never rewritten: geometry of a parcel version cannot be edited in place,
--    and parcel rows cannot be deleted. Changes go through a mutation (04_mutation.sql).
CREATE OR REPLACE FUNCTION protect_parcel_history() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'parcel rows are never deleted; retire them through a mutation';
  END IF;
  IF NOT ST_Equals(OLD.geom, NEW.geom) AND current_setting('lrmis.allow_geom_fix', true) IS DISTINCT FROM 'on' THEN
    RAISE EXCEPTION 'geometry of parcel % cannot be edited in place; open an intiqal', OLD.khasra_no;
  END IF;
  IF OLD.valid_to IS NOT NULL THEN
    RAISE EXCEPTION 'parcel version % is retired and read-only', OLD.parcel_id;
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER parcel_protect BEFORE UPDATE OR DELETE ON parcel
  FOR EACH ROW EXECUTE FUNCTION protect_parcel_history();

-- 3. Shares in a khewat must never exceed 1 (checked at commit, so a transfer can
--    remove the seller and add the buyer inside one transaction)
CREATE OR REPLACE FUNCTION check_khewat_shares() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE total numeric;
BEGIN
  SELECT sum(share_num::numeric / share_den) INTO total FROM khewat_owner
  WHERE mauza_id = NEW.mauza_id AND khewat_no = NEW.khewat_no AND valid_to IS NULL;
  IF total > 1.000001 THEN
    RAISE EXCEPTION 'shares in khewat % add up to %, more than 1', NEW.khewat_no, round(total, 4);
  END IF;
  RETURN NULL;
END $$;

CREATE CONSTRAINT TRIGGER khewat_shares_le_one AFTER INSERT OR UPDATE ON khewat_owner
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION check_khewat_shares();
