"""
Geometry engine for land mutations (intiqal) with Shapely 2.

    taqseem (partition)  split_by_area()     one parcel -> n parcels by area share
    tamleek / merge      merge()             adjoining parcels -> one parcel
    repair               repair()            invalid ring -> valid polygon
    snap                 snap_to_neighbours() close digitising slivers within a tolerance
    checks               mutation_checks()   the QA a mutation must pass before approval

    python mutation_engine.py 41//7 0.4      # demo split on the shared mauza
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import shapely
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

KANAL = 505.857
MARLA = KANAL / 20


def _long_axis_is_x(poly: Polygon) -> bool:
    minx, miny, maxx, maxy = poly.bounds
    return (maxx - minx) >= (maxy - miny)


def split_by_area(poly: Polygon, shares: list[float], tol_m2: float = 0.01) -> list[Polygon]:
    """Cut a parcel into pieces whose areas follow `shares` (they must sum to 1).
    Cuts run across the longer side, as a field is usually divided in Punjab.
    Each cut position is found by bisection, so areas are exact to `tol_m2`."""
    if abs(sum(shares) - 1) > 1e-9:
        raise ValueError("shares must sum to 1")
    if not poly.is_valid:
        raise ValueError("repair the parcel before splitting it")
    minx, miny, maxx, maxy = poly.bounds
    along_x = _long_axis_is_x(poly)
    lo_edge, hi_edge = (minx, maxx) if along_x else (miny, maxy)
    pieces, rest, start = [], poly, lo_edge
    for share in shares[:-1]:
        target = poly.area * share
        lo, hi = start, hi_edge
        for _ in range(60):
            mid = (lo + hi) / 2
            cutter = box(start - 1, miny - 1, mid, maxy + 1) if along_x else box(minx - 1, start - 1, maxx + 1, mid)
            a = rest.intersection(cutter).area
            if abs(a - target) < tol_m2:
                break
            lo, hi = (mid, hi) if a < target else (lo, mid)
        piece = rest.intersection(cutter)
        pieces.append(shapely.normalize(piece))
        rest = rest.difference(cutter)
        start = mid
    pieces.append(shapely.normalize(rest))
    return pieces


def merge(polys: list[Polygon]) -> Polygon:
    """Merge adjoining parcels. Refuses parcels that do not touch."""
    u = unary_union(polys)
    if u.geom_type != "Polygon":
        raise ValueError("parcels are not contiguous; cannot merge into one khasra")
    return shapely.normalize(u)


def repair(poly: Polygon) -> Polygon:
    """Make a ring valid. A bow-tie from swapped vertices becomes its convex hull
    when that keeps the area close to the record; otherwise use make_valid."""
    if poly.is_valid:
        return poly
    hull = poly.convex_hull
    fixed = shapely.make_valid(poly)
    return hull if fixed.area < 0.75 * hull.area else max(getattr(fixed, "geoms", [fixed]), key=lambda g: g.area)


def snap_to_neighbours(poly: Polygon, neighbours: list[Polygon], tolerance: float = 5.0) -> Polygon:
    """Move each vertex that no neighbour shares onto the nearest neighbour vertex
    within `tolerance` metres (a digitising slip). Shared vertices never move."""
    shared = {tuple(round(c, 3) for c in pt) for n in neighbours for pt in n.exterior.coords}
    others = shapely.points(list(shared)) if shared else []
    coords = []
    for x, y in list(poly.exterior.coords)[:-1]:
        if (round(x, 3), round(y, 3)) in shared or not len(others):
            coords.append((x, y))
            continue
        d = shapely.distance(shapely.Point(x, y), others)
        k = int(d.argmin())
        coords.append((others[k].x, others[k].y) if d[k] <= tolerance else (x, y))
    return Polygon(coords)


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


def mutation_checks(parent: Polygon, children: list[Polygon], neighbours: list[Polygon]) -> list[Check]:
    total = sum(c.area for c in children)
    worst_overlap = max((c.intersection(n).area for c in children for n in neighbours), default=0.0)
    inner = max((a.intersection(b).area for i, a in enumerate(children) for b in children[i + 1:]), default=0.0)
    return [
        Check("children are valid polygons", all(c.is_valid and c.geom_type == "Polygon" for c in children)),
        Check("area conserved (0.1%)", abs(total - parent.area) / parent.area < 0.001, f"{total:.2f} vs {parent.area:.2f} m2"),
        Check("children do not overlap each other", inner < 0.01, f"{inner:.3f} m2"),
        Check("no overlap with neighbours (>1 m2)", worst_overlap < 1.0, f"largest {worst_overlap:.2f} m2"),
        Check("each child at least 1 marla", all(c.area >= MARLA for c in children)),
    ]


def next_khasra_numbers(base: str, existing: list[str], n: int) -> list[str]:
    """41//7 split twice -> 41//7/1, 41//7/2; if /1 and /2 exist -> /3, /4."""
    killa = base.split("/")[0] + "//" + base.split("//")[1].split("/")[0]
    used = [int(e.split("/")[-1]) for e in existing if e.startswith(killa + "/") and e.count("/") == 3]
    start = max(used, default=0) + 1
    return [f"{killa}/{start + i}" for i in range(n)]


def _demo(khasra: str, share: float) -> None:
    import geopandas as gpd
    data = Path(__file__).resolve().parents[2] / "data" / "mauza_421" / "parcels.gpkg"
    p = gpd.read_file(data, layer="parcel_truth")
    row = p[p.khasra_no == khasra]
    if row.empty:
        sys.exit(f"khasra {khasra} not found")
    parent = row.geometry.iloc[0]
    nb = p[p.touches(parent) | p.intersects(parent)]
    nb = [g for g, k in zip(nb.geometry, nb.khasra_no) if k != khasra]
    kids = split_by_area(parent, [share, 1 - share])
    names = next_khasra_numbers(khasra, p.khasra_no.tolist(), 2)
    for n, k in zip(names, kids):
        t = round(k.area / MARLA)
        print(f"{n}: {t // 20} kanal {t % 20} marla ({k.area:.1f} m2)")
    for c in mutation_checks(parent, kids, nb):
        print(("PASS " if c.passed else "FAIL ") + c.name, c.detail)


if __name__ == "__main__":
    _demo(sys.argv[1] if len(sys.argv) > 1 else "41//8", float(sys.argv[2]) if len(sys.argv) > 2 else 0.5)
