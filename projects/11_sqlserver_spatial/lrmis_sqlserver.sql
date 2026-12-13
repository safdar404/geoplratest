/* ------------------------------------------------------------------------------------
   LRMIS parcel model in SQL Server spatial (T-SQL). UNTESTED in this repo's CI:
   written for SQL Server 2019/2022 (geometry type, SRID 32643 = WGS 84 / UTM 43N).
   Mirrors project 10 (PostGIS) so the two can be compared line by line.
   ------------------------------------------------------------------------------------ */
IF SCHEMA_ID('lrmis') IS NULL EXEC('CREATE SCHEMA lrmis');
GO

CREATE TABLE lrmis.mauza (
    mauza_id    int PRIMARY KEY,
    hadbast_no  int NOT NULL UNIQUE,
    name        nvarchar(100) NOT NULL,
    shape       geometry NOT NULL
);
GO

CREATE TABLE lrmis.parcel (
    parcel_id       bigint IDENTITY(1,1) PRIMARY KEY,
    mauza_id        int            NOT NULL,
    khasra_no       nvarchar(20)   NOT NULL,
    khewat_no       int            NULL,
    land_use        nvarchar(30)   NULL,
    record_area_m2  decimal(12,2)  NULL,
    shape           geometry       NOT NULL,          -- planar, metres (use geography only for lat/long)
    valid_from      date           NOT NULL,
    valid_to        date           NULL,
    parent_id       bigint         NULL REFERENCES lrmis.parcel(parcel_id),
    intiqal_no      int            NULL,
    CONSTRAINT ck_parcel_srid  CHECK (shape.STSrid = 32643),
    CONSTRAINT ck_parcel_valid CHECK (shape.STIsValid() = 1)
);
GO

-- Spatial index: SQL Server uses a multi-level grid, so it needs the data extent (BOUNDING_BOX).
-- Punjab in UTM 43N, generous: x 150 km..850 km, y 3,100 km..3,700 km
CREATE SPATIAL INDEX six_parcel_shape ON lrmis.parcel(shape)
USING GEOMETRY_AUTO_GRID
WITH (BOUNDING_BOX = (150000, 3100000, 850000, 3700000), CELLS_PER_OBJECT = 16);
GO
CREATE INDEX ix_parcel_current ON lrmis.parcel(mauza_id, khasra_no) WHERE valid_to IS NULL;  -- filtered index
GO

CREATE TABLE lrmis.mutation (
    intiqal_no   int IDENTITY(2051,1) PRIMARY KEY,
    mauza_id     int NOT NULL,
    type         nvarchar(20) NOT NULL,
    status       nvarchar(20) NOT NULL,
    parcel_id    bigint NOT NULL REFERENCES lrmis.parcel(parcel_id),
    opened_by    sysname NOT NULL,
    opened_at    datetime2 NOT NULL DEFAULT sysdatetime()
);
CREATE TABLE lrmis.mutation_part (
    intiqal_no  int REFERENCES lrmis.mutation(intiqal_no),
    part_no     int,
    shape       geometry NOT NULL,
    PRIMARY KEY (intiqal_no, part_no)
);
GO

CREATE TABLE lrmis.audit_log (
    id         bigint IDENTITY PRIMARY KEY,
    at         datetime2 NOT NULL DEFAULT sysdatetime(),
    user_name  sysname   NOT NULL DEFAULT suser_sname(),
    action     nvarchar(30),
    row_id     bigint,
    before     nvarchar(max),
    after      nvarchar(max)
);
GO

-- Audit trigger: before/after as JSON (FOR JSON PATH), geometry stored as WKT
CREATE OR ALTER TRIGGER lrmis.tr_parcel_audit ON lrmis.parcel AFTER INSERT, UPDATE, DELETE AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO lrmis.audit_log(action, row_id, before, after)
    SELECT CASE WHEN i.parcel_id IS NULL THEN 'delete' WHEN d.parcel_id IS NULL THEN 'insert' ELSE 'update' END,
           COALESCE(i.parcel_id, d.parcel_id),
           (SELECT d.khasra_no, d.khewat_no, d.valid_to FOR JSON PATH, WITHOUT_ARRAY_WRAPPER),
           (SELECT i.khasra_no, i.khewat_no, i.valid_to FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)
    FROM inserted i FULL OUTER JOIN deleted d ON d.parcel_id = i.parcel_id;
END;
GO

-- Geometry of a version is never edited in place
CREATE OR ALTER TRIGGER lrmis.tr_parcel_protect ON lrmis.parcel AFTER UPDATE, DELETE AS
BEGIN
    IF EXISTS (SELECT 1 FROM deleted d LEFT JOIN inserted i ON i.parcel_id = d.parcel_id
               WHERE i.parcel_id IS NULL OR d.shape.STEquals(i.shape) = 0)
        THROW 50001, 'Parcel geometry cannot be edited or deleted in place; open an intiqal.', 1;
END;
GO

/* ---------------- QA queries (same six rules as PostGIS project 10) ---------------- */
CREATE OR ALTER PROCEDURE lrmis.qa_report @mauza_id int, @tol decimal(5,3) = 0.05 AS
BEGIN
    SET NOCOUNT ON;
    WITH cur AS (SELECT * FROM lrmis.parcel WHERE mauza_id = @mauza_id AND valid_to IS NULL)
    SELECT 'duplicate_id' AS rule, khasra_no, CONCAT(COUNT(*), ' polygons') AS detail
    FROM cur GROUP BY khasra_no HAVING COUNT(*) > 1
    UNION ALL
    SELECT 'overlap', a.khasra_no,
           CONCAT('overlaps ', b.khasra_no, ' by ', CAST(a.shape.STIntersection(b.shape).STArea() AS int), ' m2')
    FROM cur a JOIN cur b WITH (INDEX(six_parcel_shape))
      ON a.parcel_id < b.parcel_id AND a.shape.STIntersects(b.shape) = 1
    WHERE a.shape.STIntersection(b.shape).STArea() > 5
    UNION ALL
    SELECT 'area_mismatch', khasra_no,
           CONCAT('map ', CAST(shape.STArea() AS int), ' vs record ', CAST(record_area_m2 AS int), ' m2')
    FROM cur
    WHERE record_area_m2 > 0 AND ABS(shape.STArea() - record_area_m2) / record_area_m2 > @tol;

    -- gaps: mauza boundary minus the union of parcels (UnionAggregate is SQL Server's ST_Union)
    SELECT 'gap' AS rule, g.geom.STArea() AS area_m2, g.geom.STAsText() AS wkt
    FROM (SELECT m.shape.STDifference(geometry::UnionAggregate(p.shape)) AS geom
          FROM lrmis.mauza m JOIN lrmis.parcel p ON p.mauza_id = m.mauza_id AND p.valid_to IS NULL
          WHERE m.mauza_id = @mauza_id GROUP BY m.shape) g
    WHERE g.geom.STArea() > 12;
END;
GO

/* ---------------- Mutation: open with a row lock, then split by area ---------------- */
CREATE OR ALTER PROCEDURE lrmis.open_intiqal
    @mauza_id int, @khasra_no nvarchar(20), @user sysname, @intiqal_no int OUTPUT
AS
BEGIN
    SET XACT_ABORT ON;
    BEGIN TRAN;
    DECLARE @pid bigint;
    SELECT @pid = parcel_id FROM lrmis.parcel WITH (UPDLOCK, ROWLOCK, NOWAIT)   -- = FOR UPDATE NOWAIT
    WHERE mauza_id = @mauza_id AND khasra_no = @khasra_no AND valid_to IS NULL;
    IF @pid IS NULL THROW 50002, 'No current parcel with that khasra number.', 1;
    INSERT INTO lrmis.mutation(mauza_id, type, status, parcel_id, opened_by)
    VALUES (@mauza_id, 'pending', 'open', @pid, @user);
    SET @intiqal_no = SCOPE_IDENTITY();
    COMMIT;
END;
GO

CREATE OR ALTER PROCEDURE lrmis.split_parcel_by_area @intiqal_no int, @share float AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @g geometry, @pid bigint, @minx float, @maxx float, @miny float, @maxy float,
            @lo float, @hi float, @mid float, @cut geometry, @a float, @target float, @i int = 0;
    SELECT @pid = m.parcel_id, @g = p.shape FROM lrmis.mutation m JOIN lrmis.parcel p ON p.parcel_id = m.parcel_id
    WHERE m.intiqal_no = @intiqal_no AND m.status = 'open';
    IF @g IS NULL THROW 50003, 'Intiqal is not open.', 1;
    SELECT @minx = @g.STEnvelope().STPointN(1).STX, @miny = @g.STEnvelope().STPointN(1).STY,
           @maxx = @g.STEnvelope().STPointN(3).STX, @maxy = @g.STEnvelope().STPointN(3).STY;
    SELECT @lo = @minx, @hi = @maxx, @target = @g.STArea() * @share;          -- cut across the E-W length
    WHILE @i < 60
    BEGIN
        SET @mid = (@lo + @hi) / 2;
        SET @cut = geometry::STGeomFromText(CONCAT('POLYGON((', @minx - 1, ' ', @miny - 1, ',', @mid, ' ', @miny - 1, ',',
                   @mid, ' ', @maxy + 1, ',', @minx - 1, ' ', @maxy + 1, ',', @minx - 1, ' ', @miny - 1, '))'), 32643);
        SET @a = @g.STIntersection(@cut).STArea();
        IF ABS(@a - @target) < 0.01 BREAK;
        IF @a < @target SET @lo = @mid ELSE SET @hi = @mid;
        SET @i += 1;
    END;
    DELETE FROM lrmis.mutation_part WHERE intiqal_no = @intiqal_no;
    INSERT INTO lrmis.mutation_part(intiqal_no, part_no, shape)
    VALUES (@intiqal_no, 1, @g.STIntersection(@cut)), (@intiqal_no, 2, @g.STDifference(@cut));
    SELECT part_no, shape.STArea() AS area_m2 FROM lrmis.mutation_part WHERE intiqal_no = @intiqal_no;
END;
GO

/* Parcel under a GPS point (the citizen-portal query) */
CREATE OR ALTER FUNCTION lrmis.parcel_at(@e float, @n float) RETURNS TABLE AS RETURN
    SELECT khasra_no, khewat_no FROM lrmis.parcel
    WHERE valid_to IS NULL AND shape.STIntersects(geometry::Point(@e, @n, 32643)) = 1;
GO
