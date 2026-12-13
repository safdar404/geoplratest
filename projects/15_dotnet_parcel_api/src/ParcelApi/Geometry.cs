namespace ParcelApi;

/// <summary>A 2D point in projected metres (WGS 84 / UTM 43N).</summary>
public readonly record struct Pt(double X, double Y);

/// <summary>
/// Minimal planar polygon geometry for cadastral parcels: area, point-in-polygon, validity,
/// half-plane clipping and exact-area splitting. In production these come from NetTopologySuite
/// (see postgis_variant/); writing them once by hand shows what the library does underneath.
/// </summary>
public static class Geo
{
    public const double Kanal = 505.857;
    public const double Marla = Kanal / 20;

    /// <summary>Shoelace formula; positive for counter-clockwise rings.</summary>
    public static double SignedArea(IReadOnlyList<Pt> ring)
    {
        double s = 0;
        for (int i = 0; i < ring.Count; i++)
        {
            var a = ring[i];
            var b = ring[(i + 1) % ring.Count];
            s += a.X * b.Y - b.X * a.Y;
        }
        return s / 2;
    }

    public static double Area(IReadOnlyList<Pt> ring) => Math.Abs(SignedArea(ring));

    public static string ToKanalMarla(double m2)
    {
        var marlas = (int)Math.Round(m2 / Marla);
        return $"{marlas / 20} kanal {marlas % 20} marla";
    }

    /// <summary>Ray casting: count crossings of a horizontal ray.</summary>
    public static bool Contains(IReadOnlyList<Pt> ring, Pt p)
    {
        bool inside = false;
        for (int i = 0, j = ring.Count - 1; i < ring.Count; j = i++)
        {
            var (a, b) = (ring[i], ring[j]);
            if ((a.Y > p.Y) != (b.Y > p.Y) && p.X < (b.X - a.X) * (p.Y - a.Y) / (b.Y - a.Y) + a.X)
                inside = !inside;
        }
        return inside;
    }

    static double Cross(Pt o, Pt a, Pt b) => (a.X - o.X) * (b.Y - o.Y) - (a.Y - o.Y) * (b.X - o.X);

    static bool SegmentsCross(Pt a, Pt b, Pt c, Pt d) =>
        Cross(a, b, c) * Cross(a, b, d) < 0 && Cross(c, d, a) * Cross(c, d, b) < 0;

    /// <summary>A ring is valid when it has 3+ points, non-zero area and no self-intersection.</summary>
    public static bool IsValid(IReadOnlyList<Pt> ring)
    {
        int n = ring.Count;
        if (n < 3 || Area(ring) < 1e-6) return false;
        for (int i = 0; i < n; i++)
            for (int j = i + 2; j < n; j++)
            {
                if (i == 0 && j == n - 1) continue;          // neighbouring edges share a vertex
                if (SegmentsCross(ring[i], ring[(i + 1) % n], ring[j], ring[(j + 1) % n])) return false;
            }
        return true;
    }

    /// <summary>Keep the part of the ring where a*x + b*y + c &lt;= 0 (Sutherland–Hodgman, one edge).</summary>
    public static List<Pt> ClipHalfPlane(IReadOnlyList<Pt> ring, double a, double b, double c)
    {
        var o = new List<Pt>();
        for (int i = 0; i < ring.Count; i++)
        {
            var p = ring[i];
            var q = ring[(i + 1) % ring.Count];
            double fp = a * p.X + b * p.Y + c, fq = a * q.X + b * q.Y + c;
            if (fp <= 0) o.Add(p);
            if ((fp < 0 && fq > 0) || (fp > 0 && fq < 0))
            {
                double t = fp / (fp - fq);
                o.Add(new Pt(p.X + t * (q.X - p.X), p.Y + t * (q.Y - p.Y)));
            }
        }
        return o;
    }

    /// <summary>
    /// Taqseem: split a convex-ish parcel into two parts across its longer side so the first
    /// part has <paramref name="share"/> of the area, found by bisection to 0.01 m².
    /// </summary>
    public static (List<Pt> Part1, List<Pt> Part2) SplitByArea(IReadOnlyList<Pt> ring, double share)
    {
        if (share <= 0 || share >= 1) throw new ArgumentOutOfRangeException(nameof(share), "share must be between 0 and 1");
        if (!IsValid(ring)) throw new InvalidOperationException("repair the parcel before splitting it");
        double minX = ring.Min(p => p.X), maxX = ring.Max(p => p.X), minY = ring.Min(p => p.Y), maxY = ring.Max(p => p.Y);
        bool alongX = maxX - minX >= maxY - minY;
        double lo = alongX ? minX : minY, hi = alongX ? maxX : maxY, target = Area(ring) * share, t = (lo + hi) / 2;
        List<Pt> Cut(double v) => alongX ? ClipHalfPlane(ring, 1, 0, -v) : ClipHalfPlane(ring, 0, 1, -v);
        for (int i = 0; i < 60; i++)
        {
            t = (lo + hi) / 2;
            double a = Area(Cut(t));
            if (Math.Abs(a - target) < 0.01) break;
            if (a < target) lo = t; else hi = t;
        }
        var part2 = alongX ? ClipHalfPlane(ring, -1, 0, t) : ClipHalfPlane(ring, 0, -1, t);
        return (Cut(t), part2);
    }
}
