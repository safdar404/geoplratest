"""
Flagship A: cadastral QA pipeline, from a contractor's raw delivery to a notification-ready mauza.

Chains the single-library projects into one reproducible run:

  1. ingest      GDAL/OGR    four files, four formats, two CRSs, missing .prj -> one UTM 43N layer  (project 03)
  2. enrich      pandas      fill attributes the KML lost from the LRMIS register extract, by khasra
  3. validate    Fiona       schema, khasra format, closed rings, Punjab envelope                  (project 04)
  4. QA (before) GeoPandas   six topology and record rules                                         (project 01)
  5. auto-fix    Shapely     repair bow-ties, snap slipped vertices, renumber duplicates            (project 02)
  6. QA (after)  GeoPandas   what is left needs a human: unlinked parcels, record-area mismatches
  7. crop check  Rasterio    NDVI per parcel vs the recorded crop (girdawari)                       (project 05)
  8. publish     GDAL        optional load into PostGIS
  9. report      HTML        one self-contained file: before/after maps, rule table, fix log, review list

    python pipeline.py --out out/                       # report: out/qa_report.html
    python pipeline.py --out out/ --pg "dbname=lrmis user=gis password=gis host=localhost"
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import sys
import time
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for p in ("01_geopandas_parcel_qa", "02_shapely_mutation_engine", "03_gdal_ogr_etl", "04_fiona_stream_validator", "05_rasterio_crop_monitor"):
    sys.path.insert(0, str(ROOT / "projects" / p))
try:                                  # GDAL's own Python bindings (osgeo); optional so the pipeline
    import contractor_etl as etl      # also runs where only pip wheels exist (Streamlit Cloud)
except ImportError:
    etl = None
import crop_monitor as crops          # noqa: E402
import mutation_engine as geom        # noqa: E402
import parcel_qa as qa                # noqa: E402
import stream_validator as fiona_v    # noqa: E402

DATA = ROOT / "data" / "mauza_421"
TOPOLOGY_RULES = {"invalid_geometry", "duplicate_id", "overlap", "gap"}
COLUMNS = ["pid", "khasra_no", "murabba", "killa", "khewat_no", "land_use", "record_area_m2", "source_file", "qa_note"]


def ingest(files: list[Path], out_gpkg: Path) -> dict:
    """Step 1. GDAL/OGR (project 03) when osgeo is installed, otherwise the same logic with pyogrio."""
    if etl is not None:
        return etl.merge(files, out_gpkg)
    frames = []
    for f in files:
        if f.suffix.lower() == ".csv":
            df = pd.read_csv(f)
            g = gpd.GeoDataFrame(df.drop(columns="wkt"), geometry=gpd.GeoSeries.from_wkt(df.wkt), crs=None)
        else:
            g = gpd.read_file(f, engine="pyogrio")
        if g.crs is None:                                   # missing .prj / plain CSV: infer from the extent
            minx, miny = g.total_bounds[:2]
            g = g.set_crs(4326 if -180 <= minx <= 180 and -90 <= miny <= 90 else 32643)
        if "Name" in g and "khasra_no" in g:                # KML keeps both the placemark name and the field
            g = g.drop(columns="Name")
        g = g.to_crs(32643).rename(columns={"record_are": "record_area_m2", "Name": "khasra_no"})
        g["source_file"], g["qa_note"] = f.name, ""
        g.geometry = g.geometry.force_2d()
        frames.append(g[[c for c in COLUMNS if c in g.columns] + ["geometry"]])
    merged = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=32643)
    for c in COLUMNS:
        if c not in merged:
            merged[c] = None
    merged[COLUMNS + ["geometry"]].to_file(out_gpkg, layer="parcel", engine="pyogrio")
    return {"features": len(merged), "repaired": 0, "by_file": merged.source_file.value_counts().to_dict()}


def enrich(p: gpd.GeoDataFrame, register: pd.DataFrame, log: list) -> gpd.GeoDataFrame:
    """Contractors deliver geometry; the register is the source of truth for attributes."""
    reg = register.drop_duplicates("khasra_no").set_index("khasra_no")
    filled = 0
    for col in ("record_area_m2", "land_use", "murabba", "killa"):
        miss = p[col].isna()
        if not miss.any():
            continue
        p[col] = p[col].astype(object).where(~miss, p["khasra_no"].map(reg[col]))
        filled += int(miss.sum() - p[col].isna().sum())
    log.append(f"enrich: filled {filled} missing attribute values from the register extract")
    return p


def auto_fix(p: gpd.GeoDataFrame, issues: gpd.GeoDataFrame, log: list) -> gpd.GeoDataFrame:
    p = p.copy()
    # 1 repair invalid rings
    for i in p.index[~p.is_valid]:
        p.at[i, "geometry"] = geom.repair(p.at[i, "geometry"])
        log.append(f"repair: {p.at[i, 'khasra_no']} self-intersection fixed")
    # 2 snap slipped vertices of parcels involved in overlaps or gaps
    involved = set()
    for r in issues[issues.rule.isin(["overlap", "gap"])].itertuples():
        involved |= set(p.index[p.intersects(r.geometry.buffer(0.5))])
    for i in sorted(involved):
        nb = [g for j, g in p.geometry.items() if j != i and g.distance(p.at[i, "geometry"]) < 6]
        new = geom.snap_to_neighbours(p.at[i, "geometry"], nb, tolerance=5.0)
        if not new.equals(p.at[i, "geometry"]):
            moved = new.symmetric_difference(p.at[i, "geometry"]).area
            p.at[i, "geometry"] = new
            log.append(f"snap: {p.at[i, 'khasra_no']} vertices snapped to neighbours ({moved:.0f} m2 changed)")
    # 3 renumber duplicates: keep the first, give the others the next free number in the killa
    for k, g in p[p.duplicated("khasra_no", keep=False)].groupby("khasra_no"):
        for i in g.index[1:]:
            new = geom.next_khasra_numbers(k, p.khasra_no.tolist(), 1)[0]
            log.append(f"renumber: duplicate {k} -> {new} (needs patwari confirmation)")
            p.at[i, "khasra_no"] = new
    return p


def plot_png(p: gpd.GeoDataFrame, issues: gpd.GeoDataFrame, title: str) -> str:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 5.4))
    p.plot(ax=ax, facecolor="#e8eef7", edgecolor="#5b6b8c", linewidth=.4)
    colors = {"error": "#e0115f", "warning": "#f0a202"}
    for sev, g in issues.groupby("severity"):
        g.plot(ax=ax, facecolor=colors[sev], edgecolor=colors[sev], alpha=.85, linewidth=1.2)
    ax.set_title(title, fontsize=11)
    ax.set_axis_off()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def report(out: Path, before, after, fix_log, crop_report, stats) -> Path:
    rules = ["invalid_geometry", "duplicate_id", "no_record_link", "overlap", "gap", "area_mismatch"]
    rows = "".join(f"<tr><td>{r}</td><td>{(before.rule == r).sum()}</td><td>{(after.rule == r).sum()}</td></tr>" for r in rules)
    review = "".join(f"<tr><td>{html.escape(r.rule)}</td><td>{html.escape(str(r.khasra_no))}</td><td>{html.escape(r.detail)}</td></tr>"
                     for r in after.itertuples())
    flagged = crop_report[crop_report.status != "consistent"]
    crop_rows = "".join(f"<tr><td>{html.escape(r.khasra_no)}</td><td>{html.escape(r.recorded_crop)}</td><td>{r.ndvi_mean:.2f}</td>"
                        f"<td>{html.escape(r.status)}</td></tr>" for r in flagged.itertuples())
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cadastral QA report: mauza 421</title><style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:1100px;margin:0 auto;padding:24px;color:#0b1f4b}}
h1{{font-size:30px;margin:0}} h2{{margin-top:28px}} .small{{color:#566283;font-size:13px}}
table{{border-collapse:collapse;width:100%}} th,td{{text-align:left;padding:6px 8px;border-bottom:1px solid #d5dbe8}}
td:nth-child(n+2){{font-variant-numeric:tabular-nums}} .maps{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}}
img{{width:100%;border:1px solid #d5dbe8}} .kpi{{display:flex;flex-wrap:wrap;gap:12px}} .kpi div{{border:1px solid #d5dbe8;border-radius:8px;padding:8px 14px}}
.kpi b{{display:block;font-size:24px}} ol{{font-size:14px}}</style></head><body>
<h1>Cadastral QA report: mauza Nawan Kot (HB 421)</h1>
<p class="small">Synthetic demo data · generated {time.strftime('%Y-%m-%d %H:%M')} · pipeline run in {stats['seconds']:.1f} s</p>
<div class="kpi"><div><b>{stats['features']}</b>parcels ingested from {stats['files']} files</div>
<div><b>{len(before)}</b>issues found</div><div><b>{len(before) - len(after)}</b>fixed automatically</div>
<div><b>{len(after)}</b>left for human review</div><div><b>{len(flagged)}</b>girdawari mismatches</div></div>
<h2>Before and after automatic fixes</h2>
<div class="maps"><img alt="Issues before fixes" src="data:image/png;base64,{stats['png_before']}"><img alt="Issues after fixes" src="data:image/png;base64,{stats['png_after']}"></div>
<table><thead><tr><th>Rule</th><th>Before</th><th>After</th></tr></thead><tbody>{rows}</tbody></table>
<h2>Left for human review</h2><p class="small">These need the register or a field visit, so the pipeline does not change them.</p>
<table><thead><tr><th>Rule</th><th>Khasra</th><th>Detail</th></tr></thead><tbody>{review}</tbody></table>
<h2>Girdawari check (NDVI vs recorded crop)</h2>
<table><thead><tr><th>Khasra</th><th>Recorded crop</th><th>NDVI</th><th>Status</th></tr></thead><tbody>{crop_rows}</tbody></table>
<h2>Fix log</h2><ol>{''.join(f'<li>{html.escape(x)}</li>' for x in fix_log)}</ol>
</body></html>"""
    path = out / "qa_report.html"
    path.write_text(doc)
    return path


def run(out: Path, pg: str | None = None) -> dict:
    t0 = time.time()
    out.mkdir(parents=True, exist_ok=True)
    log: list[str] = []
    files = sorted(f for f in (DATA / "contractor_delivery").iterdir() if f.suffix.lower() in (".shp", ".geojson", ".kml", ".csv"))
    st = ingest(files, out / "merged.gpkg")                                               # 1
    log.append(f"ingest ({'GDAL/OGR' if etl else 'pyogrio'}): {st['features']} features from {len(files)} files; "
               f"{st['repaired']} repaired by OGR MakeValid")
    register = gpd.read_file(DATA / "parcels.gpkg", layer="parcel", ignore_geometry=True)  # LRMIS register extract
    merged = enrich(gpd.read_file(out / "merged.gpkg"), register, log)                     # 3 (before validation:
    for c in ("murabba", "killa", "khewat_no"):                                            #    KML lost required fields)
        merged[c] = pd.to_numeric(merged[c]).astype("Int64")
    merged["record_area_m2"] = pd.to_numeric(merged["record_area_m2"])
    merged.to_file(out / "enriched.gpkg", layer="parcel", engine="pyogrio")
    v = fiona_v.validate(out / "enriched.gpkg", out / "validated.gpkg")                   # 2
    log.append(f"validate: {v['valid']} valid, {v['rejected']} rejected")
    p = gpd.read_file(out / "validated.gpkg", layer="valid")
    # OGR's MakeValid kept only part of the bow-tie; restore the delivered ring so our repair sees the original
    delivered = gpd.read_file(DATA / "parcels.gpkg", layer="parcel")
    bad = delivered[~delivered.is_valid].set_index("khasra_no").geometry
    for i in p.index[p.qa_note.fillna("").str.contains("MakeValid")]:
        if p.at[i, "khasra_no"] in bad.index:
            p.at[i, "geometry"] = bad[p.at[i, "khasra_no"]]
    mauza = gpd.read_file(DATA / "parcels.gpkg", layer="mauza")
    kh = pd.read_csv(DATA / "khewat.csv")
    before = qa.run_qa(p, mauza, kh)                                                      # 4
    fixed = auto_fix(p, before, log)                                                      # 5
    after = qa.run_qa(fixed, mauza, kh)                                                   # 6
    fixed.to_file(out / "mauza_421_clean.gpkg", layer="parcel", engine="pyogrio")
    nd, prof = crops.ndvi(DATA / "ms_4band_1m.tif")                                       # 7
    cr = crops.girdawari_check(crops.zonal_stats(nd, prof, fixed), fixed.khasra_no.map(
                               register.drop_duplicates("khasra_no").set_index("khasra_no").crop).fillna("unknown"))
    if pg and etl is not None:                                                            # 8
        etl.load_postgis(out / "mauza_421_clean.gpkg", pg, table="parcel_clean")
        log.append("publish: loaded parcel_clean into PostGIS")
    stats = {"features": st["features"], "files": len(files), "seconds": time.time() - t0,
             "png_before": plot_png(p, before, f"Before: {len(before)} issues"),
             "png_after": plot_png(fixed, after, f"After auto-fix: {len(after)} issues")}
    path = report(out, before, after, log, cr, stats)                                    # 9
    summary = {"before": before.rule.value_counts().to_dict(), "after": after.rule.value_counts().to_dict(),
               "girdawari_flags": int((cr.status != "consistent").sum()), "report": str(path)}
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--pg")
    a = ap.parse_args()
    print(json.dumps(run(a.out, a.pg), indent=2))


if __name__ == "__main__":
    main()
