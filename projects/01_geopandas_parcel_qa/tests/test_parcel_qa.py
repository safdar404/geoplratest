import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import parcel_qa as qa  # noqa: E402

KEY = json.loads((qa.DATA / "qa_answer_key.json").read_text())


def _issues(layer="parcel"):
    p, mauza, kh = qa.load(qa.DATA / "parcels.gpkg", layer, qa.DATA / "khewat.csv")
    return qa.run_qa(p, mauza, kh)


def test_every_planted_error_is_found():
    found = _issues()
    for k in KEY:
        rule = k["error"]
        hits = found[found.rule == rule]
        if rule in ("gap", "overlap"):
            assert any(k["khasra_no"] in d or k["khasra_no"] == n for d, n in zip(hits.detail, hits.khasra_no)), k
        else:
            assert k["khasra_no"] in hits.khasra_no.tolist(), k


def test_clean_reference_passes_topology():
    p, mauza, kh = qa.load(qa.DATA / "parcels.gpkg", "parcel_truth", qa.DATA / "khewat.csv")
    issues = qa.run_qa(p, None, kh)
    assert set(issues.rule) <= {"area_mismatch"} and len(issues) == 0
