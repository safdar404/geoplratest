-- -----------------------------------------------------------------------------------
-- LRMIS parcel model in Oracle Spatial (SDO_GEOMETRY, PL/SQL). UNTESTED in this repo's CI:
-- written for Oracle Database 19c / 23ai. SRID 32643 = WGS 84 / UTM 43N.
-- Mirrors project 10 (PostGIS).
-- -----------------------------------------------------------------------------------

CREATE TABLE parcel (
  parcel_id       NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  mauza_id        NUMBER        NOT NULL,
  khasra_no       VARCHAR2(20)  NOT NULL,
  khewat_no       NUMBER,
  land_use        VARCHAR2(30),
  record_area_m2  NUMBER(12,2),
  geom            SDO_GEOMETRY  NOT NULL,
  valid_from      DATE          NOT NULL,
  valid_to        DATE,
  parent_id       NUMBER REFERENCES parcel(parcel_id),
  intiqal_no      NUMBER
);

-- Oracle needs the layer registered in USER_SDO_GEOM_METADATA before it can be indexed.
-- Tolerance 0.005 m: two points closer than 5 mm are the same point.
INSERT INTO user_sdo_geom_metadata (table_name, column_name, diminfo, srid)
VALUES ('PARCEL', 'GEOM',
        SDO_DIM_ARRAY(SDO_DIM_ELEMENT('E', 150000, 850000, 0.005),
                      SDO_DIM_ELEMENT('N', 3100000, 3700000, 0.005)), 32643);

CREATE INDEX parcel_sidx ON parcel(geom) INDEXTYPE IS MDSYS.SPATIAL_INDEX_V2
  PARAMETERS ('layer_gtype=POLYGON');
CREATE INDEX parcel_current_ix ON parcel(mauza_id, khasra_no, valid_to);

CREATE TABLE mutation (
  intiqal_no  NUMBER GENERATED ALWAYS AS IDENTITY (START WITH 2051) PRIMARY KEY,
  mauza_id    NUMBER NOT NULL,
  type        VARCHAR2(20) NOT NULL,
  status      VARCHAR2(20) NOT NULL,
  parcel_id   NUMBER NOT NULL REFERENCES parcel(parcel_id),
  opened_by   VARCHAR2(60) NOT NULL,
  opened_at   TIMESTAMP DEFAULT SYSTIMESTAMP
);

-- A polygon in SDO_GEOMETRY: gtype 2003 = 2D polygon; elem_info (1,1003,1) = exterior ring, straight lines
-- INSERT INTO parcel (mauza_id, khasra_no, khewat_no, geom, valid_from) VALUES (421, '41//8', 12,
--   SDO_GEOMETRY(2003, 32643, NULL, SDO_ELEM_INFO_ARRAY(1, 1003, 1),
--                SDO_ORDINATE_ARRAY(431334.1,3492762.1, 431401.2,3492762.1, 431401.2,3492822.4,
--                                   431334.1,3492822.4, 431334.1,3492762.1)), DATE '2019-06-30');

-- ---------------- QA queries ----------------
-- 1 invalid geometry (returns e.g. 13349 = self-intersection)
SELECT khasra_no, SDO_GEOM.VALIDATE_GEOMETRY_WITH_CONTEXT(geom, 0.005) AS reason
FROM parcel WHERE valid_to IS NULL AND SDO_GEOM.VALIDATE_GEOMETRY_WITH_CONTEXT(geom, 0.005) <> 'TRUE';

-- 2 overlaps: SDO_JOIN uses the spatial index on both sides, then measure the overlap area
SELECT a.khasra_no, b.khasra_no AS other,
       SDO_GEOM.SDO_AREA(SDO_GEOM.SDO_INTERSECTION(a.geom, b.geom, 0.005), 0.005) AS overlap_m2
FROM TABLE(SDO_JOIN('PARCEL', 'GEOM', 'PARCEL', 'GEOM', 'mask=OVERLAPBDYINTERSECT')) j
JOIN parcel a ON a.rowid = j.rowid1
JOIN parcel b ON b.rowid = j.rowid2
WHERE a.parcel_id < b.parcel_id AND a.valid_to IS NULL AND b.valid_to IS NULL
  AND SDO_GEOM.SDO_AREA(SDO_GEOM.SDO_INTERSECTION(a.geom, b.geom, 0.005), 0.005) > 5;

-- 3 map area vs record area beyond 5 %
SELECT khasra_no, ROUND(SDO_GEOM.SDO_AREA(geom, 0.005)) AS map_m2, record_area_m2
FROM parcel
WHERE valid_to IS NULL AND record_area_m2 > 0
  AND ABS(SDO_GEOM.SDO_AREA(geom, 0.005) - record_area_m2) / record_area_m2 > 0.05;

-- 4 parcel under a point (SDO_RELATE uses the index)
SELECT khasra_no FROM parcel
WHERE valid_to IS NULL
  AND SDO_RELATE(geom, SDO_GEOMETRY(2001, 32643, SDO_POINT_TYPE(431500, 3492700, NULL), NULL, NULL),
                 'mask=ANYINTERACT') = 'TRUE';

-- 5 parcels within 200 m of a road point (SDO_WITHIN_DISTANCE uses the index)
SELECT COUNT(*) FROM parcel
WHERE valid_to IS NULL
  AND SDO_WITHIN_DISTANCE(geom, SDO_GEOMETRY(2001, 32643, SDO_POINT_TYPE(431500, 3492700, NULL), NULL, NULL),
                          'distance=200 unit=M') = 'TRUE';

-- ---------------- PL/SQL: open an intiqal with a row lock ----------------
CREATE OR REPLACE PROCEDURE open_intiqal (
  p_mauza IN NUMBER, p_khasra IN VARCHAR2, p_user IN VARCHAR2, p_intiqal OUT NUMBER
) AS
  v_id parcel.parcel_id%TYPE;
BEGIN
  SELECT parcel_id INTO v_id FROM parcel
  WHERE mauza_id = p_mauza AND khasra_no = p_khasra AND valid_to IS NULL
  FOR UPDATE NOWAIT;                                   -- ORA-00054 at once if another officer holds it
  INSERT INTO mutation (mauza_id, type, status, parcel_id, opened_by)
  VALUES (p_mauza, 'pending', 'open', v_id, p_user)
  RETURNING intiqal_no INTO p_intiqal;
EXCEPTION
  WHEN NO_DATA_FOUND THEN
    RAISE_APPLICATION_ERROR(-20001, 'No current parcel ' || p_khasra || ' in mauza ' || p_mauza);
END open_intiqal;
/

-- Never edit geometry of a version in place
CREATE OR REPLACE TRIGGER parcel_protect
BEFORE UPDATE OF geom OR DELETE ON parcel FOR EACH ROW
BEGIN
  RAISE_APPLICATION_ERROR(-20002, 'Parcel geometry cannot be edited or deleted in place; open an intiqal.');
END;
/
