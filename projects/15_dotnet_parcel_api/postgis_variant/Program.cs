// Production variant of the parcel API: ASP.NET Core 8 + Npgsql + NetTopologySuite over the
// PostGIS LRMIS database (project 10). Compiled in GitHub Actions; not run against a database there.
//
//   export ConnectionStrings__Lrmis="Host=localhost;Database=lrmis;Username=gis;Password=gis"
//   dotnet run
using NetTopologySuite.Features;
using NetTopologySuite.Geometries;
using NetTopologySuite.IO.Converters;
using Npgsql;

var builder = WebApplication.CreateBuilder(args);

// NpgsqlDataSource pools connections; UseNetTopologySuite maps PostGIS geometry <-> NTS Geometry
var dsb = new NpgsqlDataSourceBuilder(builder.Configuration.GetConnectionString("Lrmis"));
dsb.UseNetTopologySuite();
builder.Services.AddSingleton(dsb.Build());
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.Converters.Add(new GeoJsonConverterFactory()));
var app = builder.Build();

// One current parcel as a GeoJSON Feature (geometry read straight into an NTS Polygon)
app.MapGet("/api/v1/mauza/{mauza:int}/parcels/{**khasra}", async (NpgsqlDataSource ds, int mauza, string khasra) =>
{
    await using var cmd = ds.CreateCommand(
        "SELECT khasra_no, khewat_no, land_use, geom FROM lrmis.parcel " +
        "WHERE mauza_id = $1 AND khasra_no = $2 AND valid_to IS NULL");
    cmd.Parameters.AddWithValue(mauza);
    cmd.Parameters.AddWithValue(khasra);
    await using var r = await cmd.ExecuteReaderAsync();
    if (!await r.ReadAsync()) return Results.NotFound();
    var geom = r.GetFieldValue<Geometry>(3);
    var attrs = new AttributesTable
    {
        { "khasra_no", r.GetString(0) }, { "khewat_no", r.IsDBNull(1) ? null : r.GetInt32(1) },
        { "land_use", r.GetString(2) }, { "area_m2", Math.Round(geom.Area, 1) }, { "is_valid", geom.IsValid },
    };
    return Results.Ok(new Feature(geom, attrs));
});

// Parcel under a point: the GiST index does the work inside PostGIS
app.MapGet("/api/v1/locate", async (NpgsqlDataSource ds, double e, double n) =>
{
    await using var cmd = ds.CreateCommand("SELECT khasra_no, khewat_no FROM lrmis.parcel_at($1, $2)");
    cmd.Parameters.AddWithValue(e);
    cmd.Parameters.AddWithValue(n);
    await using var r = await cmd.ExecuteReaderAsync();
    return await r.ReadAsync() ? Results.Ok(new { khasra_no = r.GetString(0), khewat_no = r.GetInt32(1) }) : Results.NotFound();
});

// Open an intiqal: the stored procedure locks the row (FOR UPDATE NOWAIT); map DB errors to HTTP
app.MapPost("/api/v1/mutations", async (NpgsqlDataSource ds, OpenRequest req) =>
{
    try
    {
        await using var cmd = ds.CreateCommand("SELECT lrmis.open_intiqal($1, $2, 'pending', $3)");
        cmd.Parameters.AddWithValue(req.Mauza);
        cmd.Parameters.AddWithValue(req.KhasraNo);
        cmd.Parameters.AddWithValue(req.User);
        var no = (int)(await cmd.ExecuteScalarAsync())!;
        return Results.Created($"/api/v1/mutations/{no}", new { intiqal_no = no });
    }
    catch (PostgresException ex) when (ex.SqlState == PostgresErrorCodes.LockNotAvailable)
    {
        return Results.StatusCode(423);
    }
    catch (PostgresException ex) when (ex.SqlState == PostgresErrorCodes.RaiseException)
    {
        return Results.Conflict(new { error = ex.MessageText });
    }
});

// Client-side topology check with NTS before sending a draft: valid, no overlap with neighbours
app.MapPost("/api/v1/check-draft", async (NpgsqlDataSource ds, Feature draft) =>
{
    var g = draft.Geometry;
    await using var cmd = ds.CreateCommand(
        "SELECT khasra_no, geom FROM lrmis.parcel WHERE valid_to IS NULL AND geom && ST_Expand($1, 1)");
    cmd.Parameters.AddWithValue(g);
    var overlaps = new List<object>();
    await using var r = await cmd.ExecuteReaderAsync();
    while (await r.ReadAsync())
    {
        var n = r.GetFieldValue<Geometry>(1);
        var a = g.Intersection(n).Area;
        if (a > 1) overlaps.Add(new { khasra_no = r.GetString(0), overlap_m2 = Math.Round(a, 1) });
    }
    return Results.Ok(new { valid = g.IsValid, area_m2 = Math.Round(g.Area, 2), overlaps });
});

app.Run();

public record OpenRequest(int Mauza, string KhasraNo, string User);
