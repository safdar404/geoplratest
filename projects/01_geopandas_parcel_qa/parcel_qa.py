"""
Cadastral topology QA with GeoPandas.

Checks a mauza's parcels against six rules before notification and writes
a CSV report, a GeoPackage of error geometries and a PNG map.

    python parcel_qa.py                         # uses the shared demo mauza
    python parcel_qa.py --parcels my.gpkg --layer parcel --khewat khewat.csv --out out/
"""
from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.ops import unary_union

DATA = Path(__file__).resolve().parents[2] / "data" / "mauza_421"
UTM43N = 32643
AREA_TOLERANCE = 0.05      # 5% map vs record
MIN_OVERLAP_M2 = 5.0      # smaller slivers are digitising noise
MIN_GAP_M2 = 12.0


def load(parcels: Path, layer: str, khewat_csv: Path | None):
    p = gpd.read_file(parcels, layer=layer).to_crs(UTM43N)
    mauza = gpd.read_file(parcels, layer="mauza").to_crs(UTM43N) if layer == "parcel" else None
    kh = pd.read_csv(khewat_csv) if khewat_csv else None
    return p, mauza, kh


def check_validity(p: gpd.GeoDataFrame) -> list[dict]:
    bad = p[~p.is_valid]
    from shapely.validation import explain_validity
    return [{"rule": "invalid_geometry", "severity": "error", "khasra_no": r.khasra_no,
             "detail": explain_validity(r.geometry), "geometry": r.geometry} for r in bad.itertuples()]


def check_duplicates(p: gpd.GeoDataFrame) -> list[dict]:
    d = p[p.duplicated("khasra_no", keep=False)]
    return [{"rule": "duplicate_id", "severity": "error", "khasra_no": k,
             "detail": f"{len(g)} polygons share this khasra number", "geometry": unary_union(g.geometry.values)}
            for k, g in d.groupby("khasra_no")]


def check_record_link(p: gpd.GeoDataFrame, kh: pd.DataFrame | None) -> list[dict]:
    if kh is None:
        return []
    missing = p[~p.khewat_no.isin(kh.khewat_no)]
    return [{"rule": "no_record_link", "severity": "error", "khasra_no": r.khasra_no,
             "detail": f"khewat {r.khewat_no} not in register", "geometry": r.geometry} for r in missing.itertuples()]


def check_overlaps(p: gpd.GeoDataFrame) -> list[dict]:
    v = p[p.is_valid].reset_index(drop=True)
    pairs = gpd.sjoin(v, v, predicate="intersects", how="inner")          # uses the spatial index
    pairs = pairs[pairs.index < pairs.index_right]
    out = []
    for i, j in zip(pairs.index, pairs.index_right):
        inter = v.geometry[i].intersection(v.geometry[j])
        if inter.area > MIN_OVERLAP_M2:
            out.append({"rule": "overlap", "severity": "error", "khasra_no": v.khasra_no[i],
                        "detail": f"overlaps {v.khasra_no[j]} by {inter.area:.0f} m2", "geometry": inter})
    return out


def check_gaps(p: gpd.GeoDataFrame, mauza: gpd.GeoDataFrame | None) -> list[dict]:
    if mauza is None:
        return []
    # an invalid (bow-tie) parcel is reported by check_validity; use its hull so it does not also show as gaps
    covered = unary_union([g if g.is_valid else g.convex_hull for g in p.geometry])
    holes = gpd.GeoSeries([mauza.geometry.iloc[0].difference(covered)], crs=p.crs).explode(index_parts=False)
    holes = holes[holes.area > MIN_GAP_M2]
    out = []
    for g in holes:
        near = p[p.intersects(g.buffer(0.5))].khasra_no.tolist()
        out.append({"rule": "gap", "severity": "error", "khasra_no": near[0] if near else "",
                    "detail": f"{g.area:.0f} m2 unassigned between {', '.join(near)}", "geometry": g})
    return out


def check_area(p: gpd.GeoDataFrame) -> list[dict]:
    v = p[p.is_valid]
    diff = (v.area - v.record_area_m2) / v.record_area_m2
    bad = v[diff.abs() > AREA_TOLERANCE]
    return [{"rule": "area_mismatch", "severity": "warning", "khasra_no": r.khasra_no,
             "detail": f"map {r.geometry.area:.0f} m2 vs record {r.record_area_m2:.0f} m2 ({d:+.1%})", "geometry": r.geometry}
            for r, d in zip(bad.itertuples(), diff[bad.index])]


def run_qa(p, mauza, kh) -> gpd.GeoDataFrame:
    issues = (check_validity(p) + check_duplicates(p) + check_record_link(p, kh)
              + check_overlaps(p) + check_gaps(p, mauza) + check_area(p))
    return gpd.GeoDataFrame(issues, columns=["rule", "severity", "khasra_no", "detail", "geometry"],
                            geometry="geometry", crs=p.crs)


def write_outputs(p: gpd.GeoDataFrame, issues: gpd.GeoDataFrame, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    issues.drop(columns="geometry").to_csv(out / "qa_report.csv", index=False)
    if len(issues):
        issues.to_file(out / "qa_errors.gpkg", layer="issue", engine="pyogrio")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 7.5))
    p.plot(ax=ax, facecolor="#e8eef7", edgecolor="#5b6b8c", linewidth=.5)
    colors = {"error": "#e0115f", "warning": "#f0a202"}
    for sev, g in issues.groupby("severity"):
        g.plot(ax=ax, facecolor=colors[sev], edgecolor=colors[sev], alpha=.8, linewidth=1.5)
    ax.set_title(f"Mauza QA: {len(issues)} issues ({(issues.severity == 'error').sum()} errors)")
    ax.set_axis_off()
    fig.savefig(out / "qa_map.png", dpi=120, bbox_inches="tight")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parcels", type=Path, default=DATA / "parcels.gpkg")
    ap.add_argument("--layer", default="parcel")
    ap.add_argument("--khewat", type=Path, default=DATA / "khewat.csv")
    ap.add_argument("--out", type=Path, default=Path("out"))
    a = ap.parse_args()
    p, mauza, kh = load(a.parcels, a.layer, a.khewat)
    issues = run_qa(p, mauza, kh)
    write_outputs(p, issues, a.out)
    print(issues.drop(columns="geometry").to_string(index=False))
    print(f"\n{len(p)} parcels checked, {len(issues)} issues. Report in {a.out}/")


if __name__ == "__main__":
    main()
