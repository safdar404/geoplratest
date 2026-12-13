# 08 · Geocoding: citizen addresses to mauza, points to khasra

Street geocoders fail on rural Punjab addresses such as *"Chak no. 12 tehsil raiwind, fard missing"*. This geocoder matches free text against the revenue gazetteer (mauza, tehsil, district) instead, and reverse-geocodes a GPS point to the khasra and khewat under it.

| Step | How |
| --- | --- |
| Clean | lower-case, `chak no. 12` / `chak#12` / `chak12` → `chak 12`, strip punctuation |
| Remove noise words | mouza, village, near, road, fard, patwari, khasra... |
| Roman-Urdu spelling variants | `dhoolla` = `dhulla`, `mustafa abad` = `mustafabad`, `malick` = `malik` |
| Fuzzy match | RapidFuzz `WRatio` over the gazetteer; a tehsil or district named in the text boosts candidates there |
| Numbers must agree | `chak 12` can never match `chak 45` |
| Refuse weak matches | below score 80 the answer is "unmatched", for a human to review |
| Reverse geocode | point-in-polygon on the parcel layer → khasra, khewat, land use |

```bash
python mauza_geocoder.py "kot abdul malick ferozwala"
python mauza_geocoder.py --batch
pytest tests/
```

Result on the 15 sample complaints: 14 matched, 1 nonsense address correctly left unmatched.

**Skills shown:** geocoding and reverse geocoding, fuzzy matching, text normalisation for Roman Urdu.
