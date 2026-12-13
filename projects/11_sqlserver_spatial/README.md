# 11 · SQL Server spatial: the LRMIS model in T-SQL

> **Untested here.** SQL Server could not run in the build environment. Written for SQL Server 2019/2022; it mirrors the tested PostGIS project 10 so the two dialects can be compared.

| Concept | PostGIS (project 10) | SQL Server (this file) |
| --- | --- | --- |
| Geometry type | `geometry(Polygon, 32643)` | `geometry` + `CHECK (shape.STSrid = 32643)` |
| Validity constraint | trigger / `ST_IsValid` | `CHECK (shape.STIsValid() = 1)` |
| Spatial index | `USING gist (geom)` (R-tree) | `CREATE SPATIAL INDEX ... GEOMETRY_AUTO_GRID WITH (BOUNDING_BOX = ...)` (grid) |
| Partial index | `WHERE valid_to IS NULL` | filtered index `WHERE valid_to IS NULL` |
| Intersects / area | `ST_Intersects`, `ST_Area` | `STIntersects() = 1`, `STArea()` |
| Union of many | `ST_Union` | `geometry::UnionAggregate` |
| Row lock, fail fast | `FOR UPDATE NOWAIT` | `WITH (UPDLOCK, ROWLOCK, NOWAIT)` |
| Raise an error | `RAISE EXCEPTION` | `THROW 50001, '...', 1` |
| Audit JSON | `to_jsonb(OLD)` | `FOR JSON PATH, WITHOUT_ARRAY_WRAPPER` |

## Run it

```sql
-- in SSMS or Azure Data Studio (sqlcmd mode for :r)
:r lrmis_sqlserver.sql
EXEC lrmis.qa_report @mauza_id = 421;
DECLARE @no int; EXEC lrmis.open_intiqal 421, N'41//8', N'patwari.ali', @no OUTPUT;
EXEC lrmis.split_parcel_by_area @no, 0.4;
SELECT * FROM lrmis.parcel_at(431500, 3492700);
```

Load the demo parcels with GDAL: `ogr2ogr -f MSSQLSpatial "MSSQL:server=.;database=lrmis;trusted_connection=yes" parcels.gpkg parcel -nln lrmis.parcel_stage`.

**Skills shown:** SQL Server spatial, T-SQL stored procedures, triggers, spatial and filtered indexes.
