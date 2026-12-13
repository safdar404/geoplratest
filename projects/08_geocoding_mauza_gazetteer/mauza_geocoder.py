"""
Geocoding Pakistani rural addresses to a mauza, and reverse geocoding a point to a khasra.

Street-address geocoders fail on "Chak no. 12 tehsil raiwind, fard missing". This geocoder
matches free text against the revenue gazetteer (mauza, tehsil, district) instead:

  normalise()      lower-case, strip noise words (mouza, village, near, road...), unify
                   spellings (chak no. 12 -> chak 12, abad -> abad, double letters)
  geocode()        fuzzy match with RapidFuzz; tehsil or district words in the text boost
                   candidates in that tehsil; returns match, score and coordinates or "unmatched"
  reverse()        point -> khasra and khewat in the mauza (point-in-polygon on parcels)

    python mauza_geocoder.py "kot abdul malick ferozwala"
    python mauza_geocoder.py --batch          # geocode data/mauza_421/complaints.csv
"""
from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import pandas as pd
from rapidfuzz import fuzz, process
from shapely.geometry import Point

DATA = Path(__file__).resolve().parents[2] / "data" / "mauza_421"
NOISE = r"\b(mouza|mauza|moza|village|vill|near|road|side|tehsil|teh|district|distt|the|big|masjid|canal|" \
        r"patwari|fard|missing|not|available|land|dispute|khasra|no|hb|industrial|estate|\d+(?=\s*$))\b"
MIN_SCORE = 80


def clean(text: str) -> str:
    """Lower-case, unify 'chak no. 12' forms, drop punctuation."""
    t = text.lower()
    t = re.sub(r"chak\s*(no\.?|#)?\s*(\d+)", r"chak \2", t)          # chak no. 12 / chak#12 / chak12 -> chak 12
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def phonetic(t: str) -> str:
    """Spelling variants of Urdu names in Roman script: dhoolla = dhulla, mustafa abad = mustafabad."""
    t = re.sub(r"\b(\w+) (abad|wal|wala|pur)\b", r"\1\2", t)
    t = t.replace("oo", "u").replace("ee", "i").replace("ck", "k")
    t = re.sub(r"(.)\1+", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def normalise(text: str) -> str:
    return phonetic(clean(text))


def _key(name: str) -> str:
    return normalise(name)


@dataclass
class Match:
    query: str
    mauza: str | None
    tehsil: str | None
    hadbast_no: int | None
    score: float
    easting: float | None = None
    northing: float | None = None


class Geocoder:
    def __init__(self, gazetteer: pd.DataFrame):
        self.gz = gazetteer.reset_index(drop=True)
        self.keys = [_key(m) for m in self.gz.mauza]
        self.tehsils = {_key(t): t for t in self.gz.tehsil.unique()} | {_key(d): d for d in self.gz.district.unique()}

    def geocode(self, text: str) -> Match:
        q = clean(text)
        hint = next((v for k, v in self.tehsils.items() if k and k in phonetic(q)), None)
        core = phonetic(re.sub(NOISE, " ", q))
        for k in self.tehsils:
            core = re.sub(rf"\b{k}\b", " ", core)
        core = re.sub(r"\s+", " ", core).strip()
        digits = re.findall(r"\d+", core)
        if not core:
            return Match(text, None, None, None, 0)
        cands = process.extract(core, self.keys, scorer=fuzz.WRatio, limit=5)
        best = None
        for key, score, i in cands:
            row = self.gz.iloc[i]
            if digits and re.findall(r"\d+", key) != digits:          # chak 12 must not match chak 45
                continue
            s = score + (8 if hint and hint in (row.tehsil, row.district) else 0)
            if best is None or s > best[0]:
                best = (s, row)
        if best is None:
            return Match(text, None, None, None, 0)
        s, row = best
        if s < MIN_SCORE:
            return Match(text, None, None, None, round(s, 1))
        return Match(text, row.mauza, row.tehsil, int(row.hadbast_no), round(min(s, 100), 1), row.easting, row.northing)


def reverse(parcels: gpd.GeoDataFrame, easting: float, northing: float) -> dict | None:
    hit = parcels[parcels.contains(Point(easting, northing))]
    if hit.empty:
        return None
    r = hit.iloc[0]
    return {"khasra_no": r.khasra_no, "khewat_no": int(r.khewat_no), "land_use": r.land_use}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", nargs="?")
    ap.add_argument("--batch", action="store_true")
    a = ap.parse_args()
    g = Geocoder(pd.read_csv(DATA / "gazetteer.csv"))
    texts = pd.read_csv(DATA / "complaints.csv").address_text.tolist() if a.batch or not a.text else [a.text]
    rows = [g.geocode(t).__dict__ for t in texts]
    print(pd.DataFrame(rows)[["query", "mauza", "tehsil", "hadbast_no", "score"]].to_string(index=False))
    parcels = gpd.read_file(DATA / "parcels.gpkg", layer="parcel_truth")
    print("\nReverse geocode (431500, 3492700):", reverse(parcels, 431500, 3492700))


if __name__ == "__main__":
    main()
