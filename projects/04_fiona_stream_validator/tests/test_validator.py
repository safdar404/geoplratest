import sys
from pathlib import Path

import fiona

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stream_validator as sv  # noqa: E402


def test_valid_delivery_passes(tmp_path):
    s = sv.validate(sv.DATA / "parcels.gpkg", tmp_path / "v.gpkg", layer="parcel_truth")
    assert s["read"] == 132 and s["valid"] == 132


def test_bad_records_are_rejected_with_reasons(tmp_path):
    src = tmp_path / "bad.gpkg"
    schema = {"geometry": "Unknown", "properties": {"khasra_no": "str", "khewat_no": "int", "murabba": "int"}}
    sq = [(431300, 3492500), (431350, 3492500), (431350, 3492550), (431300, 3492550), (431300, 3492500)]
    with fiona.open(src, "w", driver="GPKG", crs=fiona.crs.CRS.from_epsg(32643), schema=schema) as d:
        d.write({"geometry": {"type": "Polygon", "coordinates": [sq]}, "properties": {"khasra_no": "41//3", "khewat_no": 2, "murabba": 41}})
        d.write({"geometry": {"type": "Polygon", "coordinates": [sq]}, "properties": {"khasra_no": "41-3", "khewat_no": None, "murabba": 41}})
        d.write({"geometry": {"type": "Point", "coordinates": (10, 10)}, "properties": {"khasra_no": "41//4", "khewat_no": 2, "murabba": 41}})
    s = sv.validate(src, tmp_path / "v.gpkg")
    assert s["valid"] == 1 and s["rejected"] == 2
    assert s["bad khasra format"] == 1 and s["missing khewat_no"] == 1 and s["not a polygon"] == 1
    with fiona.open(tmp_path / "v.gpkg", layer="rejected") as r:
        assert all(f["properties"]["reason"] for f in r)


def test_urdu_names_round_trip(tmp_path):
    p = tmp_path / "owners.shp"
    sv.write_urdu_owners(p)
    assert (tmp_path / "owners.cpg").read_text().strip().upper() in ("UTF-8", "UTF8")
    with fiona.open(p) as r:
        assert next(iter(r))["properties"]["owner_ur"] == "محمد اسلم ولد غلام رسول"
