# 12 · Oracle Spatial: the LRMIS model with SDO_GEOMETRY

> **Untested here.** Oracle Database could not run in the build environment. Written for Oracle 19c / 23ai; it mirrors the tested PostGIS project 10.

| Concept | PostGIS | Oracle Spatial |
| --- | --- | --- |
| Geometry | `geometry(Polygon, 32643)` | `SDO_GEOMETRY(2003, 32643, NULL, SDO_ELEM_INFO_ARRAY(1,1003,1), SDO_ORDINATE_ARRAY(...))` |
| Before indexing | nothing | register extent and tolerance in `USER_SDO_GEOM_METADATA` |
| Spatial index | GiST | `INDEXTYPE IS MDSYS.SPATIAL_INDEX_V2` |
| Validity | `ST_IsValidReason` | `SDO_GEOM.VALIDATE_GEOMETRY_WITH_CONTEXT(geom, 0.005)` |
| Intersects | `ST_Intersects` | `SDO_RELATE(a, b, 'mask=ANYINTERACT') = 'TRUE'` |
| Spatial join | `JOIN ... ON ST_Intersects` | `TABLE(SDO_JOIN(...))` |
| Within distance | `ST_DWithin` | `SDO_WITHIN_DISTANCE(..., 'distance=200 unit=M')` |
| Area | `ST_Area` | `SDO_GEOM.SDO_AREA(geom, 0.005)` |
| Row lock | `FOR UPDATE NOWAIT` | `FOR UPDATE NOWAIT` (ORA-00054 if locked) |

Load the demo parcels with GDAL's OCI driver: `ogr2ogr -f OCI OCI:user/pass@host/service parcels.gpkg parcel -nln PARCEL_STAGE`.

**Skills shown:** Oracle Spatial, SDO_GEOMETRY, spatial metadata and indexing, PL/SQL.
