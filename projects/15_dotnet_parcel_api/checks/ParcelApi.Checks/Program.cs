// Dependency-free checks for ParcelApi: geometry rules plus the live API over HTTP.
// dotnet run --project checks/ParcelApi.Checks      (exit code 0 = all passed)
using System.Diagnostics;
using System.Net.Http.Json;
using System.Text.Json.Nodes;
using ParcelApi;

int failed = 0, passed = 0;
void Check(string name, bool ok)
{
    if (ok) passed++; else failed++;
    Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {name}");
}

var repo = FindUp("data/mauza_421/parcels_utm43n.geojson");
var store = new ParcelStore(repo);

// ---- geometry ----
var sq = new List<Pt> { new(0, 0), new(10, 0), new(10, 10), new(0, 10) };
Check("square area 100", Math.Abs(Geo.Area(sq) - 100) < 1e-9);
Check("point inside / outside", Geo.Contains(sq, new Pt(5, 5)) && !Geo.Contains(sq, new Pt(15, 5)));
Check("bow-tie is invalid", !Geo.IsValid(new List<Pt> { new(0, 0), new(10, 0), new(0, 10), new(10, 10) }));
Check("1 kanal = 20 marla", Geo.ToKanalMarla(Geo.Kanal) == "1 kanal 0 marla");
var killa = store.Find("41//8")!;
foreach (var share in new[] { 0.5, 0.25, 0.8 })
{
    var (a, b) = Geo.SplitByArea(killa.Ring, share);
    Check($"split {share:P0}: share exact to 0.01 m2", Math.Abs(Geo.Area(a) - killa.AreaM2 * share) < 0.01);
    Check($"split {share:P0}: area conserved", Math.Abs(Geo.Area(a) + Geo.Area(b) - killa.AreaM2) < 0.01);
}

// ---- data QA: same planted errors as the Python and PostGIS projects ----
var qa = System.Text.Json.JsonSerializer.Serialize(store.Qa());
Check("132 parcels loaded", store.Parcels.Count == 132);
Check("finds invalid 51//19", qa.Contains("\"invalid_geometry\",\"khasra_no\":\"51//19\""));
Check("finds duplicate 41//20", qa.Contains("\"duplicate_id\",\"khasra_no\":\"41//20\""));
Check("finds area mismatch 42//4", qa.Contains("\"area_mismatch\",\"khasra_no\":\"42//4\""));

// ---- API over HTTP: start the real app on a free port ----
var port = 5099;
var psi = new ProcessStartInfo("dotnet", $"\"{typeof(ParcelStore).Assembly.Location}\" --urls http://127.0.0.1:{port}")
{ RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
psi.Environment["PARCELS_GEOJSON"] = repo;
using var proc = Process.Start(psi)!;
using var http = new HttpClient(new HttpClientHandler { UseProxy = false }) { BaseAddress = new Uri($"http://127.0.0.1:{port}") };
for (int i = 0; i < 50; i++)
{
    try { if ((await http.GetAsync("/api/v1/health")).IsSuccessStatusCode) break; } catch { }
    await Task.Delay(200);
}
try
{
    var health = await http.GetFromJsonAsync<JsonObject>("/api/v1/health");
    Check("GET /health -> 132 parcels", health!["parcels"]!.GetValue<int>() == 132);
    var one = await http.GetFromJsonAsync<JsonObject>("/api/v1/parcels/41//8");
    Check("GET /parcels/41//8 (slashes in path)", one!["properties"]!["khasra_no"]!.GetValue<string>() == "41//8");
    Check("GET unknown parcel -> 404", (await http.GetAsync("/api/v1/parcels/99//1")).StatusCode == System.Net.HttpStatusCode.NotFound);
    var c = killa.Ring.Aggregate((x, y) => new Pt(x.X + y.X, x.Y + y.Y));
    var mid = new Pt(c.X / killa.Ring.Count, c.Y / killa.Ring.Count);
    var loc = await http.GetFromJsonAsync<JsonObject>($"/api/v1/locate?e={mid.X}&n={mid.Y}");
    Check("GET /locate -> 41//8", loc!["khasra_no"]!.GetValue<string>() == "41//8");
    var split = await http.PostAsJsonAsync("/api/v1/parcels/split-preview", new { khasraNo = "41//8", share = 0.4 });
    var sj = await split.Content.ReadFromJsonAsync<JsonObject>();
    Check("POST /split-preview conserves area", sj!["area_conserved"]!.GetValue<bool>());
    var bad = await http.PostAsJsonAsync("/api/v1/parcels/split-preview", new { khasraNo = "51//19", share = 0.4 });
    Check("split of invalid parcel -> 409", bad.StatusCode == System.Net.HttpStatusCode.Conflict);
}
finally
{
    proc.Kill(true);
}

Console.WriteLine($"\n{passed} passed, {failed} failed");
return failed == 0 ? 0 : 1;

static string FindUp(string rel)
{
    var d = new DirectoryInfo(AppContext.BaseDirectory);
    while (d != null && !File.Exists(Path.Combine(d.FullName, rel))) d = d.Parent;
    return d == null ? throw new FileNotFoundException(rel) : Path.Combine(d.FullName, rel);
}
