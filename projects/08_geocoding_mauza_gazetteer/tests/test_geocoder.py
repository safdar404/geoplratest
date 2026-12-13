import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mauza_geocoder as mg  # noqa: E402

G = mg.Geocoder(pd.read_csv(mg.DATA / "gazetteer.csv"))


@pytest.mark.parametrize("text,expected", [
    ("Land dispute near big masjid, nawan kot, lahore", "Nawan Kot"),
    ("Chak no. 12 tehsil raiwind, fard missing", "Chak 12"),
    ("kot abdul malick ferozwala sheikhupura", "Kot Abdul Malik"),
    ("Mouza Jalo near canal", "Jallo"),
    ("Chak45 kasur khasra 7", "Chak 45"),
    ("NAWAN-KOT HB 421", "Nawan Kot"),
    ("mohlan wal multan road lahore", "Mohlanwal"),
    ("village dhoolla", "Dhulla"),
    ("mustafa abad lahore", "Mustafabad"),
])
def test_messy_addresses(text, expected):
    assert G.geocode(text).mauza == expected


def test_nonsense_is_not_forced_to_a_match():
    m = G.geocode("Unknown place xyz")
    assert m.mauza is None


def test_reverse_geocode_finds_khasra():
    p = gpd.read_file(mg.DATA / "parcels.gpkg", layer="parcel_truth")
    c = p.geometry.iloc[20].representative_point()
    assert mg.reverse(p, c.x, c.y)["khasra_no"] == p.khasra_no.iloc[20]
    assert mg.reverse(p, 0, 0) is None
