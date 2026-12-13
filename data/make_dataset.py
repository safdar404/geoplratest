"""
Build the shared synthetic dataset used by every project in this repo.

One demo mauza ("Nawan Kot", hadbast 421) laid out like a canal-colony village:
4 murabbas x 25 killas, each killa about 220 x 198 ft (1 acre, 8 kanal), some
killas split into 2-3 khasras. Everything is synthetic: no real owner or record.

Outputs (data/mauza_421/):
  parcels_utm43n.geojson, parcels_wgs84.geojson   the delivered parcels for web and .NET apps
  parcels.gpkg            layer "parcel"  (as delivered, with known QA errors)
                          layer "parcel_truth" (clean reference geometry)
                          layer "mauza"   (hadbast boundary)
                          layer "road"    (road / track network, LineString)
                          layer "facility" (record centre, patwar khana, school...)
  khewat.csv, owner.csv, khewat_owner.csv, mutation_history.csv
  ortho_rgb_0p5m.tif      3-band synthetic orthophoto, 0.5 m, EPSG:32643
  ms_4band_1m.tif         4-band (B,G,R,NIR) synthetic multispectral, 1 m
  gnss_corners.csv        WGS 84 lat/lon field survey of killa corners (with noise)
  gazetteer.csv           50 synthetic mauzas with tehsil/district and centroid
  complaints.csv          messy citizen addresses for the geocoding project
  contractor_delivery/    the same parcels in SHP (no .prj), KML, GeoJSON, CSV-WKT

Run:  python data/make_dataset.py
"""
from __future__ import annotations

import csv
import json
import math
import shutil
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point, Polygon, box, mapping

OUT = Path(__file__).resolve().parent / "mauza_421"
CRS = "EPSG:32643"                     # WGS 84 / UTM zone 43N
E0, N0 = 431200.0, 3492400.0           # south-west corner of the mauza (near Lahore)
KW, KH = 67.06, 60.35                  # killa width (E-W) and height (N-S) in metres
G = 10                                 # 10 x 10 killas = 2 x 2 murabbas
W, H = G * KW, G * KH
KANAL = 505.857
MARLA = KANAL / 20
rng = np.random.default_rng(20261215)

FN = ["Muhammad Aslam", "Ghulam Rasool", "Allah Ditta", "Muhammad Iqbal", "Abdul Ghafoor",
      "Nazir Ahmad", "Muhammad Akram", "Riaz Hussain", "Bashir Ahmad", "Muhammad Tariq",
      "Zafar Iqbal", "Khalid Mehmood", "Imran Ali", "Shahid Nawaz", "Muhammad Yousaf", "Fazal Din"]
FF = ["Naseem Bibi", "Rukhsana Bibi", "Shamim Akhtar", "Parveen Bibi", "Zahida Perveen"]
FA = ["Fateh Muhammad", "Noor Din", "Sher Muhammad", "Karam Din", "Ali Muhammad",
      "Wali Muhammad", "Ghulam Nabi", "Rehmat Ali"]
SHARES = [[(1, 1)], [(1, 2), (1, 2)], [(1, 2), (1, 4), (1, 4)], [(1, 3), (1, 3), (1, 3)], [(2, 3), (1, 3)]]
CROPS = ["wheat", "wheat", "wheat", "young_wheat", "mustard", "sugarcane", "berseem", "stubble", "ploughed"]
MURABBA = {(0, 1): 41, (1, 1): 42, (0, 0): 51, (1, 0): 52}

khewats: dict[int, dict] = {}
owners: list[dict] = []
khewat_owner: list[dict] = []
history: list[dict] = []


def pick(seq):
    return seq[int(rng.integers(len(seq)))]


def new_khewat() -> int:
    no = len(khewats) + 1
    khewats[no] = {"khewat_no": no, "khatauni_no": no * 2 - 1,
                   "cultivation": "Khud kasht" if rng.random() < .7 else "Tenant: " + pick(FN) + " s/o " + pick(FA)}
    for num, den in pick(SHARES):
        female = rng.random() < .18
        name = pick(FF) if female else pick(FN)
        rel = (" d/o " if rng.random() < .5 else " w/o ") if female else " s/o "
        oid = len(owners) + 1
        owners.append({"owner_id": oid, "name": name, "parentage": rel.strip() + " " + pick(FA)})
        khewat_owner.append({"khewat_no": no, "owner_id": oid, "share_num": num, "share_den": den})
    for _ in range(int(rng.integers(0, 3))):
        history.append({"intiqal_no": int(1200 + rng.integers(700)), "khewat_no": no,
                        "date": f"{2016 + rng.integers(9)}-{1 + rng.integers(12):02d}-{1 + rng.integers(28):02d}",
                        "type": pick(["Wirasat", "Bay", "Hiba", "Rehn redeemed"])})
    return no


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def build_parcels() -> gpd.GeoDataFrame:
    # Shared grid nodes, jittered inside murabbas so killas are not perfect rectangles.
    nodes = [[None] * (G + 1) for _ in range(G + 1)]
    for i in range(G + 1):
        for j in range(G + 1):
            fixed = i % 5 == 0 or j % 5 == 0
            jx, jy = (0.0, 0.0) if fixed else rng.uniform(-1.8, 1.8, 2)
            nodes[i][j] = (E0 + i * KW + jx, N0 + j * KH + jy)
    rows = []
    cur = new_khewat()
    for mr in (1, 0):
        for mc in (0, 1):
            mu = MURABBA[(mc, mr)]
            for kr in range(5):
                for kc in range(5):
                    killa = kr * 5 + kc + 1 if kr % 2 == 0 else kr * 5 + (5 - kc)
                    i, j = mc * 5 + kc, mr * 5 + (4 - kr)
                    a, b, c, d = nodes[i][j], nodes[i + 1][j], nodes[i + 1][j + 1], nodes[i][j + 1]
                    if rng.random() < .3:
                        cur = new_khewat()
                    r = rng.random()
                    n = 1 if r < .68 else 2 if r < .94 else 3
                    cuts = [0, 1] if n == 1 else [0, .35 + rng.random() * .3, 1] if n == 2 else \
                        [0, .3 + rng.random() * .1, .62 + rng.random() * .1, 1]
                    use = "abadi" if (mu == 41 and kc <= 1 and kr <= 1) else "orchard" if (mu == 52 and kc >= 3) \
                        else "banjar" if rng.random() < .05 else "cultivated"
                    for k in range(n):
                        poly = Polygon([lerp(a, b, cuts[k]), lerp(a, b, cuts[k + 1]),
                                        lerp(d, c, cuts[k + 1]), lerp(d, c, cuts[k])])
                        kh = new_khewat() if (n > 1 and rng.random() < .5) else cur
                        crop = {"abadi": "built_up", "orchard": "orchard", "banjar": "fallow"}.get(use) or pick(CROPS)
                        rows.append({"mauza_id": 421, "murabba": mu, "killa": killa,
                                     "khasra_no": f"{mu}//{killa}" + (f"/{k + 1}" if n > 1 else ""),
                                     "land_use": use, "crop": crop, "khewat_no": kh,
                                     "valid_from": "2019-06-30", "geometry": poly})
    gdf = gpd.GeoDataFrame(rows, crs=CRS)
    gdf["record_area_m2"] = (gdf.area / MARLA).round() * MARLA
    gdf.insert(0, "pid", [f"LHR-421-{s.replace('//', '-').replace('/', '-')}" for s in gdf.khasra_no])
    return gdf, nodes


def inject_errors(gdf: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, list[dict]]:
    """Errors a digitising contractor might deliver. Returned list is the answer key."""
    g = gdf.copy()
    whole = g[(g.khasra_no.str.count("/") == 2) & (g.land_use == "cultivated")].index.tolist()
    key = []

    def shift(idx, which, dx):
        pts = list(g.at[idx, "geometry"].exterior.coords)[:-1]
        for w in which:
            pts[w] = (pts[w][0] + dx, pts[w][1])
        g.at[idx, "geometry"] = Polygon(pts)

    ov, gp, iv = whole[5], whole[25], whole[45]
    shift(ov, (1, 2), 4.0)                       # east edge pushed 4 m into the neighbour
    key.append({"error": "overlap", "khasra_no": g.at[ov, "khasra_no"]})
    shift(gp, (0, 3), 3.0)                       # west edge pulled in 3 m: leaves a gap
    key.append({"error": "gap", "khasra_no": g.at[gp, "khasra_no"]})
    pts = list(g.at[iv, "geometry"].exterior.coords)[:-1]
    pts[2], pts[3] = pts[3], pts[2]              # bow-tie: self-intersection
    g.at[iv, "geometry"] = Polygon(pts)
    key.append({"error": "invalid_geometry", "khasra_no": g.at[iv, "khasra_no"]})
    others = [i for i in g.index if i not in (ov, gp, iv)]
    for i, f in ((others[5], 1.14), (others[38], .85), (others[77], 1.09)):
        g.at[i, "record_area_m2"] = round(g.at[i, "record_area_m2"] * f / MARLA) * MARLA
        key.append({"error": "area_mismatch", "khasra_no": g.at[i, "khasra_no"]})
    g.at[others[60], "khewat_no"] = -1           # -1 = no link to the register
    key.append({"error": "no_record_link", "khasra_no": g.at[others[60], "khasra_no"]})
    a = others[20]
    b = next(i for i in others[25:] if g.at[i, "murabba"] == g.at[a, "murabba"] and "/" not in g.at[i, "khasra_no"].split("//")[1])
    g.at[b, "khasra_no"] = g.at[a, "khasra_no"]  # duplicate parcel ID
    key.append({"error": "duplicate_id", "khasra_no": g.at[a, "khasra_no"]})
    return g, key


def build_roads() -> gpd.GeoDataFrame:
    x0, y0 = E0, N0
    lines = [
        ("Metalled road", "paved", [(x0 - 400, y0 + H / 2), (x0 + W + 900, y0 + H / 2)]),
        ("Link road to tehsil", "paved", [(x0 + W + 900, y0 + H / 2), (x0 + W + 900, y0 - 700)]),
        ("Murabba track", "track", [(x0 + W / 2, y0), (x0 + W / 2, y0 + H)]),
        ("South boundary track", "track", [(x0, y0), (x0 + W, y0)]),
        ("North boundary track", "track", [(x0, y0 + H), (x0 + W, y0 + H)]),
        ("West boundary track", "track", [(x0, y0), (x0, y0 + H)]),
        ("East boundary track", "track", [(x0 + W, y0), (x0 + W, y0 + H)]),
        ("West access", "paved", [(x0 - 400, y0 + H / 2), (x0 - 400, y0 + H + 600)]),
    ]
    rows = []
    for name, kind, pts in lines:
        rows.append({"name": name, "surface": kind, "speed_kmh": 40 if kind == "paved" else 15,
                     "geometry": LineString(pts)})
    return gpd.GeoDataFrame(rows, crs=CRS)


def build_facilities() -> gpd.GeoDataFrame:
    rows = [
        ("Arazi Record Centre (tehsil)", "record_centre", E0 + W + 900, N0 - 700),
        ("Patwar khana", "patwar_khana", E0 + 40, N0 + H / 2),
        ("Government school", "school", E0 + W / 2, N0 + H),
        ("Basic health unit", "health", E0 - 400, N0 + H + 600),
    ]
    return gpd.GeoDataFrame([{"name": n, "type": t, "geometry": Point(x, y)} for n, t, x, y in rows], crs=CRS)


CROP_RGB = {"wheat": (85, 125, 46), "young_wheat": (127, 158, 74), "mustard": (201, 181, 58),
            "sugarcane": (58, 102, 41), "berseem": (74, 138, 49), "stubble": (180, 157, 108),
            "ploughed": (123, 101, 73), "orchard": (70, 98, 48), "built_up": (150, 142, 128),
            "fallow": (171, 157, 124)}
# near-infrared surface reflectance (0-1): green crops reflect strongly, soil and roofs weakly
CROP_NIR = {"wheat": .45, "young_wheat": .38, "mustard": .45, "sugarcane": .50, "berseem": .48,
            "stubble": .22, "ploughed": .17, "orchard": .42, "built_up": .17, "fallow": .20}


def build_rasters(truth: gpd.GeoDataFrame, roads: gpd.GeoDataFrame) -> None:
    for res, name, bands in ((0.5, "ortho_rgb_0p5m.tif", 3), (1.0, "ms_4band_1m.tif", 4)):
        w, h = int(W / res), int(H / res)
        tr = from_origin(E0, N0 + H, res, res)
        crops = list(CROP_RGB)
        cls = rasterize(((geom, crops.index(c) + 1) for geom, c in zip(truth.geometry, truth.crop)),
                        out_shape=(h, w), transform=tr, fill=0, dtype="uint8")
        pid = rasterize(((geom, i + 1) for i, geom in enumerate(truth.geometry)), out_shape=(h, w),
                        transform=tr, fill=0, dtype="int32")
        yy, xx = np.mgrid[0:h, 0:w]
        # crop rows: stripes along each field's long (E-W) axis, 3.5-4 m apart
        rows = (np.sin(yy * res / 3.8 * 2 * np.pi + (pid % 7)) * 0.5 + 0.5)
        patch = rng.normal(0, 1, (h // 20 + 1, w // 20 + 1))
        patch = np.kron(patch, np.ones((20, 20)))[:h, :w]
        lut = np.array([(134, 118, 90)] + [CROP_RGB[c] for c in crops], dtype=float)
        nir_lut = np.array([.18] + [CROP_NIR[c] for c in crops], dtype=float)
        rgb = lut[cls]
        textured = np.isin(cls, [crops.index(c) + 1 for c in ("wheat", "young_wheat", "mustard", "sugarcane", "berseem", "stubble", "ploughed")])
        rgb[textured] *= (0.92 + 0.08 * rows[textured])[:, None]
        rgb *= (1 + 0.04 * patch)[..., None]
        nir = nir_lut[cls] * (1 + 0.05 * patch)
        # field bunds and roads
        bund = rasterize(((g.exterior, 1) for g in truth.geometry), out_shape=(h, w), transform=tr, fill=0, dtype="uint8")
        rgb[bund == 1] = (196, 180, 138); nir[bund == 1] = .2
        road = rasterize(((g.buffer(3 if s == "paved" else 2), 1) for g, s in zip(roads.geometry, roads.surface)),
                         out_shape=(h, w), transform=tr, fill=0, dtype="uint8")
        rgb[road == 1] = (95, 95, 90); nir[road == 1] = .12
        # tree crowns: orchards on a 6 m grid, plus road-side trees
        trees = [(x, y) for g, c in zip(truth.geometry, truth.crop) if c == "orchard"
                 for x in np.arange(g.bounds[0] + 3, g.bounds[2], 6) for y in np.arange(g.bounds[1] + 3, g.bounds[3], 6)
                 if g.contains(Point(x, y))]
        trees += [(E0 + x, N0 + H / 2 + s * 6) for x in np.arange(5, W, 11) for s in (-1, 1) if rng.random() < .7]
        crowns = rasterize(((Point(x, y).buffer(2.2 + rng.random()), 1) for x, y in trees), out_shape=(h, w),
                           transform=tr, fill=0, dtype="uint8")
        rgb[crowns == 1] = (48, 82, 34); nir[crowns == 1] = .46
        rgb += rng.normal(0, 5, rgb.shape)
        nir += rng.normal(0, .01, nir.shape)
        rgb = np.clip(rgb, 0, 255)
        if bands == 3:                         # 8-bit true-colour orthophoto
            data, dtype = np.moveaxis(rgb, -1, 0).astype("uint8"), "uint8"
            desc = ("red", "green", "blue")
        else:                                  # 16-bit surface reflectance x 10000, like Sentinel-2 L2A
            vis = rgb / 255 * 0.25
            data = (np.clip(np.stack([vis[..., 2], vis[..., 1], vis[..., 0], nir]), 0, 1) * 10000).astype("uint16")
            dtype, desc = "uint16", ("blue", "green", "red", "nir")
        profile = dict(driver="GTiff", width=w, height=h, count=bands, dtype=dtype, crs=CRS, transform=tr,
                       compress="deflate", tiled=True, blockxsize=256, blockysize=256)
        with rasterio.open(OUT / name, "w", **profile) as dst:
            dst.write(data)
            dst.descriptions = desc


def build_tables(truth: gpd.GeoDataFrame, nodes) -> None:
    pd.DataFrame(list(khewats.values())).to_csv(OUT / "khewat.csv", index=False)
    pd.DataFrame(owners).to_csv(OUT / "owner.csv", index=False)
    pd.DataFrame(khewat_owner).to_csv(OUT / "khewat_owner.csv", index=False)
    pd.DataFrame(history).sort_values("date").to_csv(OUT / "mutation_history.csv", index=False)
    # GNSS survey: every killa corner of murabba 41, in WGS 84 with ~2 cm RTK noise
    pts = gpd.GeoDataFrame(
        [{"point_id": f"C{i:02d}{j:02d}", "geometry": Point(nodes[i][j][0] + rng.normal(0, .02), nodes[i][j][1] + rng.normal(0, .02))}
         for i in range(0, 6) for j in range(5, 11)], crs=CRS).to_crs(4326)
    pd.DataFrame({"point_id": pts.point_id, "lat": pts.geometry.y.round(8), "lon": pts.geometry.x.round(8),
                  "ellipsoidal_h_m": np.round(205 + rng.normal(0, .5, len(pts)), 3)}).to_csv(OUT / "gnss_corners.csv", index=False)
    # Gazetteer: 50 synthetic mauzas around Lahore
    tehsils = [("Lahore City", "Lahore"), ("Lahore Cantt", "Lahore"), ("Raiwind", "Lahore"), ("Shalimar", "Lahore"),
               ("Model Town", "Lahore"), ("Ferozwala", "Sheikhupura"), ("Muridke", "Sheikhupura"), ("Kasur", "Kasur")]
    names = ["Nawan Kot", "Chak 12", "Chak 45", "Kot Abdul Malik", "Jallo", "Bhaini", "Manga Mandi", "Sundar",
             "Halloki", "Thokar", "Barki", "Kahna Nau", "Lidhar", "Bhasin", "Dhulla", "Rakh Chabeel", "Mohlanwal",
             "Mustafabad", "Sheikh Wala", "Kot Lakhpat", "Kamahan", "Attari Saroba", "Dhoopsari", "Jia Bagga",
             "Chak 108", "Chak 7", "Ladhay Wala", "Thatha Gujran", "Burj Kalan", "Ichra Kalan", "Pindi Rajputan",
             "Mananwala", "Bhatti Wala", "Chak Kamboh", "Wan Adhan", "Kotli Ghasi", "Saggian", "Shahdara Pind",
             "Batapur", "Jahman", "Bedian", "Hadyara", "Nathoke", "Pajian", "Rohi Nala", "Ganda Singh", "Baghrian",
             "Chak 21", "Kot Radha Kishan", "Dera Chahal"]
    gz = []
    for k, n in enumerate(names):
        t, d = tehsils[k % len(tehsils)]
        x, y = (E0 + W / 2, N0 + H / 2) if k == 0 else (E0 + rng.uniform(-25000, 25000), N0 + rng.uniform(-25000, 25000))
        gz.append({"hadbast_no": 421 if k == 0 else 100 + k * 7, "mauza": n, "tehsil": t, "district": d,
                   "easting": round(x, 1), "northing": round(y, 1)})
    pd.DataFrame(gz).to_csv(OUT / "gazetteer.csv", index=False)
    complaints = ["Land dispute near big masjid, nawan kot, lahore", "Chak no. 12 tehsil raiwind, fard missing",
                  "kot abdul malick ferozwala sheikhupura", "Mouza Jalo near canal", "bhaini road lahore cantt",
                  "Chak45 kasur khasra 7", "NAWAN-KOT HB 421", "Sundar industrial estate side village Sundar",
                  "halloki, raiwind road", "mohlan wal multan road lahore", "village dhoolla", "mustafa abad lahore",
                  "Kahna Nau patwari not available", "batapur near wagah", "Unknown place xyz"]
    pd.DataFrame({"complaint_id": range(1, len(complaints) + 1), "address_text": complaints}).to_csv(OUT / "complaints.csv", index=False)


def build_contractor_delivery(delivered: gpd.GeoDataFrame) -> None:
    cd = OUT / "contractor_delivery"
    cd.mkdir(exist_ok=True)
    m41 = delivered[delivered.murabba == 41].copy()
    m42 = delivered[delivered.murabba == 42].copy()
    m51 = delivered[delivered.murabba == 51].copy()
    m52 = delivered[delivered.murabba == 52].copy()
    m41.to_file(cd / "murabba_41.shp", engine="pyogrio")           # shapefile
    for ext in (".prj",):
        (cd / f"murabba_41{ext}").unlink(missing_ok=True)          # contractor forgot the .prj
    m42.to_crs(4326).to_file(cd / "murabba_42.geojson", driver="GeoJSON", engine="pyogrio")
    m51.to_crs(4326)[["khasra_no", "khewat_no", "geometry"]].to_file(cd / "murabba_51.kml", driver="KML", engine="pyogrio")
    m52.assign(wkt=m52.geometry.to_wkt()).drop(columns="geometry").to_csv(cd / "murabba_52.csv", index=False)
    (cd / "README.txt").write_text(
        "Contractor delivery for mauza 421, one file per murabba, as received.\n"
        "murabba_41.shp: UTM 43N but the .prj file is missing\n"
        "murabba_42.geojson: WGS 84\nmurabba_51.kml: WGS 84, attributes partly lost\n"
        "murabba_52.csv: WKT geometry in UTM 43N (EPSG:32643)\n")


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    truth, nodes = build_parcels()
    delivered, key = inject_errors(truth)
    roads, fac = build_roads(), build_facilities()
    gpkg = OUT / "parcels.gpkg"
    delivered.to_file(gpkg, layer="parcel", engine="pyogrio")
    truth.to_file(gpkg, layer="parcel_truth", engine="pyogrio")
    gpd.GeoDataFrame({"mauza_id": [421], "name": ["Nawan Kot (synthetic)"], "hadbast_no": [421]},
                     geometry=[box(E0, N0, E0 + W, N0 + H)], crs=CRS).to_file(gpkg, layer="mauza", engine="pyogrio")
    roads.to_file(gpkg, layer="road", engine="pyogrio")
    fac.to_file(gpkg, layer="facility", engine="pyogrio")
    (OUT / "qa_answer_key.json").write_text(json.dumps(key, indent=2))
    # GeoJSON copies for web and .NET projects: UTM 43N (RFC 7946 says WGS 84, so the UTM one is named as such)
    delivered.to_file(OUT / "parcels_utm43n.geojson", driver="GeoJSON", engine="pyogrio")
    delivered.to_crs(4326).to_file(OUT / "parcels_wgs84.geojson", driver="GeoJSON", engine="pyogrio",
                                   layer_options={"COORDINATE_PRECISION": 7})
    build_tables(truth, nodes)
    build_rasters(truth, roads)
    build_contractor_delivery(delivered)
    print(f"{len(delivered)} parcels, {len(khewats)} khewats, {len(owners)} owners -> {OUT}")


if __name__ == "__main__":
    main()
