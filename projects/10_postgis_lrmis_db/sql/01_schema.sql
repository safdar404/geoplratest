-- LRMIS-style parcel database in PostgreSQL + PostGIS
-- Every parcel version is a row: a mutation closes the old row (valid_to) and inserts new ones.
CREATE EXTENSION IF NOT EXISTS postgis;
DROP SCHEMA IF EXISTS lrmis CASCADE;
CREATE SCHEMA lrmis;
SET search_path = lrmis, public;

CREATE TABLE mauza (
  mauza_id    int PRIMARY KEY,
  hadbast_no  int UNIQUE NOT NULL,
  name        text NOT NULL,
  tehsil      text,
  district    text,
  geom        geometry(Polygon, 32643) NOT NULL
);

CREATE TABLE khewat (
  mauza_id     int REFERENCES mauza,
  khewat_no    int,
  khatauni_no  int,
  cultivation  text,
  PRIMARY KEY (mauza_id, khewat_no)
);

CREATE TABLE owner (
  owner_id   serial PRIMARY KEY,
  name       text NOT NULL,
  parentage  text
);

CREATE TABLE khewat_owner (
  mauza_id    int,
  khewat_no   int,
  owner_id    int REFERENCES owner,
  share_num   int NOT NULL CHECK (share_num > 0),
  share_den   int NOT NULL CHECK (share_den >= share_num),
  valid_from  date NOT NULL DEFAULT current_date,
  valid_to    date,
  FOREIGN KEY (mauza_id, khewat_no) REFERENCES khewat
);

CREATE TABLE parcel (
  parcel_id       bigserial PRIMARY KEY,
  mauza_id        int NOT NULL REFERENCES mauza,
  khasra_no       text NOT NULL CHECK (khasra_no ~ '^\d{1,4}//\d{1,2}(/\d{1,2})?$'),
  murabba         int,
  killa           int,
  land_use        text,
  khewat_no       int,                          -- not a hard FK: unlinked parcels must load so QA can find them
  record_area_m2  numeric(12,2),
  geom            geometry(Polygon, 32643) NOT NULL,
  valid_from      date NOT NULL,
  valid_to        date,
  parent_id       bigint REFERENCES parcel,
  intiqal_no      int                           -- the mutation that created this version
);

-- Indexes: spatial (GiST), the usual filters, and a partial index on current parcels
CREATE INDEX parcel_geom_gix     ON parcel USING gist (geom);
CREATE INDEX parcel_current_gix  ON parcel USING gist (geom) WHERE valid_to IS NULL;
CREATE INDEX parcel_khasra_idx   ON parcel (mauza_id, khasra_no) WHERE valid_to IS NULL;
CREATE INDEX parcel_khewat_idx   ON parcel (mauza_id, khewat_no);

CREATE TABLE mutation (
  intiqal_no   serial PRIMARY KEY,
  mauza_id     int REFERENCES mauza,
  type         text CHECK (type IN ('taqseem', 'bay', 'hiba', 'wirasat', 'rehn', 'pending')),
  status       text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'qa_passed', 'qa_failed', 'approved', 'cancelled')),
  parcel_id    bigint REFERENCES parcel,
  opened_by    text NOT NULL,
  opened_at    timestamptz NOT NULL DEFAULT now(),
  approved_by  text,
  approved_at  timestamptz,
  qa_result    jsonb
);
SELECT setval('mutation_intiqal_no_seq', 2050);

-- Draft geometry for a mutation, kept apart from live parcels until approval
CREATE TABLE mutation_part (
  intiqal_no  int REFERENCES mutation,
  part_no     int,
  khasra_no   text,
  khewat_no   int,
  geom        geometry(Polygon, 32643) NOT NULL,
  PRIMARY KEY (intiqal_no, part_no)
);

CREATE TABLE audit_log (
  id          bigserial PRIMARY KEY,
  at          timestamptz NOT NULL DEFAULT now(),
  user_name   text NOT NULL DEFAULT current_user,
  action      text NOT NULL,
  table_name  text,
  row_id      bigint,
  before      jsonb,
  after       jsonb
);
