"""
Fiona: stream-validate large vector deliveries record by record.

GeoPandas loads a whole file into memory. Fiona reads one feature at a time, so the
same check runs on a 5 GB district delivery as on a 50-row test file.

For every record it checks:
  - required fields present and of the right type (schema contract)
  - geometry type is Polygon and the ring is closed with >= 4 points
  - coordinates fall inside Punjab's UTM 43N / WGS 84 envelope
  - khasra number matches the murabba//killa[/sub] pattern
Good records go to one layer, rejects (with the reason) to another.
It also writes and reads Urdu owner names with an explicit UTF-8 encoding (.cpg).

    python stream_validator.py <input> --out out/validated.gpkg
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

import fiona
from fiona.crs import CRS

DATA = Path(__file__).resolve().parents[2] / "data" / "mauza_421"
KHASRA = re.compile(r"^\d{1,4}//\d{1,2}(/\d{1,2})?$")
REQUIRED = {"khasra_no": "str", "khewat_no": "int", "murabba": "int"}
PUNJAB_UTM43 = (150_000, 3_100_000, 850_000, 3_700_000)      # generous envelope, metres
PUNJAB_WGS84 = (69.0, 27.5, 75.6, 34.1)


def _envelope(crs: CRS):
    return PUNJAB_WGS84 if crs and crs.to_epsg() == 4326 else PUNJAB_UTM43


def check(feature, envelope) -> list[str]:
    reasons = []
    props = feature["properties"]
    for name, typ in REQUIRED.items():
        v = props.get(name)
        if v is None:
            reasons.append(f"missing {name}")
        elif typ == "int" and not isinstance(v, int):
            reasons.append(f"{name} not integer")
    if props.get("khasra_no") and not KHASRA.match(str(props["khasra_no"])):
        reasons.append("bad khasra format")
    geom = feature["geometry"]
    if geom is None or geom["type"] != "Polygon":
        reasons.append("not a polygon")
    else:
        ring = geom["coordinates"][0]
        if len(ring) < 4 or tuple(ring[0]) != tuple(ring[-1]):
            reasons.append("ring not closed")
        xs, ys = [c[0] for c in ring], [c[1] for c in ring]
        minx, miny, maxx, maxy = envelope
        if not (minx <= min(xs) and max(xs) <= maxx and miny <= min(ys) and max(ys) <= maxy):
            reasons.append("outside Punjab envelope")
    return reasons


def validate(src: Path, out: Path, layer: str | None = None) -> Counter:
    out.parent.mkdir(parents=True, exist_ok=True)
    stats = Counter()
    with fiona.open(src, layer=layer) as inp:
        env = _envelope(inp.crs)
        schema = dict(inp.schema)
        rej_schema = {"geometry": "Unknown", "properties": dict(schema["properties"], reason="str")}
        with fiona.open(out, "w", driver="GPKG", layer="valid", crs=inp.crs, schema=schema) as ok, \
             fiona.open(out, "w", driver="GPKG", layer="rejected", crs=inp.crs, schema=rej_schema) as bad:
            for feat in inp:                       # one record in memory at a time
                reasons = check(feat, env)
                stats["read"] += 1
                if reasons:
                    props = dict(feat["properties"], reason="; ".join(reasons))
                    bad.write({"geometry": feat["geometry"], "properties": props})
                    stats["rejected"] += 1
                    for r in reasons:
                        stats[r] += 1
                else:
                    ok.write(feat)
                    stats["valid"] += 1
    return stats


def write_urdu_owners(path: Path) -> None:
    """A shapefile with Urdu owner names; encoding='utf-8' writes the .cpg file
    so ArcGIS and QGIS read the names correctly instead of as '????'."""
    schema = {"geometry": "Point", "properties": {"khasra_no": "str", "owner_ur": "str", "owner_en": "str"}}
    rows = [("41//8", "محمد اسلم ولد غلام رسول", "Muhammad Aslam s/o Ghulam Rasool"),
            ("41//9", "نسیم بی بی زوجہ نور دین", "Naseem Bibi w/o Noor Din")]
    with fiona.open(path, "w", driver="ESRI Shapefile", crs=CRS.from_epsg(32643), schema=schema, encoding="utf-8") as dst:
        for i, (k, ur, en) in enumerate(rows):
            dst.write({"geometry": {"type": "Point", "coordinates": (431300.0 + i * 70, 3492900.0)},
                       "properties": {"khasra_no": k, "owner_ur": ur, "owner_en": en}})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", nargs="?", type=Path, default=DATA / "contractor_delivery" / "murabba_41.shp")
    ap.add_argument("--layer")
    ap.add_argument("--out", type=Path, default=Path("out/validated.gpkg"))
    a = ap.parse_args()
    for k, v in validate(a.input, a.out, a.layer).most_common():
        print(f"{k:28s}{v}")


if __name__ == "__main__":
    main()
