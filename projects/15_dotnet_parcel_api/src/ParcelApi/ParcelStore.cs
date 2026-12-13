using System.Text.Json;
using System.Text.Json.Nodes;

namespace ParcelApi;

public sealed record Parcel(string KhasraNo, int Murabba, int Killa, int KhewatNo, string LandUse,
                            double RecordAreaM2, List<Pt> Ring)
{
    public double AreaM2 => Geo.Area(Ring);
    public bool IsValid => Geo.IsValid(Ring);
    public double DiffPct => RecordAreaM2 > 0 ? (AreaM2 - RecordAreaM2) / RecordAreaM2 * 100 : 0;
}

/// <summary>Reads the mauza's parcels from GeoJSON (UTM 43N) with System.Text.Json; no GIS library.</summary>
public sealed class ParcelStore
{
    public IReadOnlyList<Parcel> Parcels { get; }

    public ParcelStore(string geojsonPath)
    {
        var root = JsonNode.Parse(File.ReadAllText(geojsonPath))!;
        Parcels = root["features"]!.AsArray().Select(f =>
        {
            var p = f!["properties"]!;
            var coords = f["geometry"]!["coordinates"]![0]!.AsArray()
                .Select(c => new Pt(c![0]!.GetValue<double>(), c[1]!.GetValue<double>())).ToList();
            coords.RemoveAt(coords.Count - 1);                         // GeoJSON repeats the first point
            return new Parcel(p["khasra_no"]!.GetValue<string>(), p["murabba"]!.GetValue<int>(),
                              p["killa"]!.GetValue<int>(), p["khewat_no"]!.GetValue<int>(),
                              p["land_use"]!.GetValue<string>(), p["record_area_m2"]!.GetValue<double>(), coords);
        }).ToList();
    }

    public Parcel? Find(string khasra) => Parcels.FirstOrDefault(p => p.KhasraNo == khasra);

    public Parcel? At(Pt point) =>
        Parcels.FirstOrDefault(p => p.IsValid && Geo.Contains(p.Ring, point));

    /// <summary>Record-level QA that needs no topology engine: validity, duplicates, area mismatch.</summary>
    public IEnumerable<object> Qa(double tolerancePct = 5)
    {
        foreach (var p in Parcels.Where(p => !p.IsValid))
            yield return new { rule = "invalid_geometry", khasra_no = p.KhasraNo };
        foreach (var g in Parcels.GroupBy(p => p.KhasraNo).Where(g => g.Count() > 1))
            yield return new { rule = "duplicate_id", khasra_no = g.Key, count = g.Count() };
        foreach (var p in Parcels.Where(p => p.IsValid && Math.Abs(p.DiffPct) > tolerancePct))
            yield return new { rule = "area_mismatch", khasra_no = p.KhasraNo, diff_pct = Math.Round(p.DiffPct, 1) };
    }

    public static JsonObject ToFeature(Parcel p, IReadOnlyList<Pt>? ring = null, string? khasra = null)
    {
        var r = ring ?? p.Ring;
        var coords = new JsonArray(r.Concat(new[] { r[0] })
            .Select(c => (JsonNode)new JsonArray(Math.Round(c.X, 3), Math.Round(c.Y, 3))).ToArray());
        return new JsonObject
        {
            ["type"] = "Feature",
            ["geometry"] = new JsonObject { ["type"] = "Polygon", ["coordinates"] = new JsonArray(coords) },
            ["properties"] = new JsonObject
            {
                ["khasra_no"] = khasra ?? p.KhasraNo,
                ["khewat_no"] = p.KhewatNo,
                ["area_m2"] = Math.Round(Geo.Area(r), 2),
                ["area_kanal_marla"] = Geo.ToKanalMarla(Geo.Area(r)),
            },
        };
    }
}
