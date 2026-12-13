import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pipeline  # noqa: E402


def test_end_to_end(tmp_path):
    s = pipeline.run(tmp_path)
    # every topology error the contractor delivered is found ...
    assert set(s["before"]) >= {"invalid_geometry", "duplicate_id", "overlap", "gap", "no_record_link", "area_mismatch"}
    # ... and fixed automatically; what remains needs the register or a field visit
    assert not set(s["after"]) & pipeline.TOPOLOGY_RULES
    assert s["after"]["no_record_link"] == 1 and s["after"]["area_mismatch"] == 3
    html = Path(s["report"]).read_text()
    assert "data:image/png;base64," in html and "Fix log" in html
    assert json.loads((tmp_path / "summary.json").read_text())["after"] == s["after"]
    assert (tmp_path / "mauza_421_clean.gpkg").exists()


def test_runs_without_gdal_bindings(tmp_path, monkeypatch):
    """Streamlit Cloud has only pip wheels: the pyogrio ingest path must give the same result."""
    monkeypatch.setattr(pipeline, "etl", None)
    s = pipeline.run(tmp_path)
    assert s["after"] == {"area_mismatch": 3, "no_record_link": 1}
