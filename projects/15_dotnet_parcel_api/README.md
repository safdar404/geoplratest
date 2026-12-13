# 15 · C# / .NET: parcel API in ASP.NET Core 8

Two versions of the same API, because PLRA's stack is .NET:

| Folder | What | Status |
| --- | --- | --- |
| `src/ParcelApi` | ASP.NET Core 8 minimal API with **no NuGet packages**: GeoJSON read with System.Text.Json, a hand-written geometry core (`Geometry.cs`: shoelace area, ray-casting point-in-polygon, self-intersection test, Sutherland–Hodgman clipping, exact-area split by bisection) | **tested** (20 checks pass) |
| `checks/ParcelApi.Checks` | Dependency-free check runner: geometry rules, the planted QA errors, and the live API over HTTP | tested |
| `postgis_variant` | Production version: Npgsql + NetTopologySuite over the PostGIS LRMIS database, DB errors mapped to 409/423 | **builds in GitHub Actions**; not run against a database |

## Endpoints (`src/ParcelApi`)

| Endpoint | Returns |
| --- | --- |
| `GET /api/v1/parcels?murabba=41` | GeoJSON FeatureCollection (UTM 43N) |
| `GET /api/v1/parcels/{**khasra}` | One parcel; the catch-all route handles slashes in `41//8/1` |
| `GET /api/v1/locate?e=&n=` | Khasra under a point |
| `GET /api/v1/qa` | Invalid geometry, duplicate IDs, area mismatch |
| `POST /api/v1/parcels/split-preview` | Taqseem preview: two parts and an area-conservation check; 409 for invalid parcels |

## Run

```bash
dotnet run --project src/ParcelApi --urls http://localhost:5080
curl localhost:5080/api/v1/parcels/41//8
curl -X POST localhost:5080/api/v1/parcels/split-preview -H "Content-Type: application/json" -d '{"khasraNo":"41//8","share":0.4}'
dotnet run --project checks/ParcelApi.Checks          # exit code 0 = all passed
```

`nuget.config` clears package sources so the tested solution builds offline; `postgis_variant/` has its own config pointing at nuget.org.

**Skills shown:** C#, .NET 8, ASP.NET Core minimal APIs, dependency injection, System.Text.Json, computational geometry, Npgsql, NetTopologySuite.
