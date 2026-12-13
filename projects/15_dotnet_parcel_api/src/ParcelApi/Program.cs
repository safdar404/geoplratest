// ASP.NET Core 8 minimal API for the demo mauza's parcels (C# / .NET).
//   dotnet run --project src/ParcelApi            -> http://localhost:5080/swagger-free endpoints below
// Data: data/mauza_421/parcels_utm43n.geojson (override with PARCELS_GEOJSON).
using System.Text.Json.Nodes;
using ParcelApi;

var builder = WebApplication.CreateBuilder(args);
var dataPath = Environment.GetEnvironmentVariable("PARCELS_GEOJSON")
               ?? Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../../../data/mauza_421/parcels_utm43n.geojson"));
builder.Services.AddSingleton(new ParcelStore(dataPath));
builder.Services.AddCors(o => o.AddDefaultPolicy(p => p.AllowAnyOrigin().AllowAnyHeader().WithMethods("GET", "POST")));
var app = builder.Build();
app.UseCors();

app.MapGet("/api/v1/health", (ParcelStore s) => Results.Ok(new { status = "ok", parcels = s.Parcels.Count }));

// All parcels as a GeoJSON FeatureCollection (UTM 43N)
app.MapGet("/api/v1/parcels", (ParcelStore s, int? murabba) =>
{
    var items = s.Parcels.Where(p => murabba is null || p.Murabba == murabba).Select(p => ParcelStore.ToFeature(p));
    return Results.Text(new JsonObject { ["type"] = "FeatureCollection", ["features"] = new JsonArray(items.ToArray<JsonNode>()) }
                        .ToJsonString(), "application/geo+json");
});

// One parcel. Khasra numbers contain slashes (41//8/1), so take the rest of the path.
app.MapGet("/api/v1/parcels/{**khasra}", (ParcelStore s, string khasra) =>
    s.Find(khasra) is { } p
        ? Results.Text(ParcelStore.ToFeature(p).ToJsonString(), "application/geo+json")
        : Results.NotFound(new { error = $"no parcel {khasra}" }));

// Reverse geocode: which khasra is under this UTM point?
app.MapGet("/api/v1/locate", (ParcelStore s, double e, double n) =>
    s.At(new Pt(e, n)) is { } p ? Results.Ok(new { khasra_no = p.KhasraNo, khewat_no = p.KhewatNo })
                                : Results.NotFound(new { error = "no parcel at this point" }));

app.MapGet("/api/v1/qa", (ParcelStore s, double? tolerance) => Results.Ok(s.Qa(tolerance ?? 5)));

// Preview a taqseem (partition) without saving: returns both parts and the area check
app.MapPost("/api/v1/parcels/split-preview", (ParcelStore s, SplitRequest req) =>
{
    if (s.Find(req.KhasraNo) is not { } p) return Results.NotFound(new { error = $"no parcel {req.KhasraNo}" });
    if (!p.IsValid) return Results.Conflict(new { error = "parcel geometry is invalid; repair it first" });
    if (req.Share is <= 0 or >= 1) return Results.BadRequest(new { error = "share must be between 0 and 1" });
    var (a, b) = Geo.SplitByArea(p.Ring, req.Share);
    var conserved = Math.Abs(Geo.Area(a) + Geo.Area(b) - p.AreaM2) < 0.01;
    return Results.Ok(new
    {
        parent = p.KhasraNo,
        area_conserved = conserved,
        parts = new[] { ParcelStore.ToFeature(p, a, p.KhasraNo + "/A"), ParcelStore.ToFeature(p, b, p.KhasraNo + "/B") },
    });
});

app.Run();

public record SplitRequest(string KhasraNo, double Share);

