"""Arazi counter demo: fard, intiqal workflow, fees, challans and an audit log on the synthetic Mauza 421.

Everything lives in the visitor's session (st.session_state) and resets on reload. Documents are marked
SPECIMEN: they are not land records and are not issued by, or affiliated with, any authority."""
from __future__ import annotations

import datetime as dt
import hashlib
from fractions import Fraction
from pathlib import Path

import geopandas as gpd
import pandas as pd
import streamlit as st
from fpdf import FPDF

from gisapp.common import kanal_marla, parcels, table
import mutation_engine as me  # noqa: E402  (on the path once gisapp.common is imported)

FONTS = Path(__file__).parent / "assets" / "fonts"
TYPES = {"Bay": ("Sale", "بیع"), "Hiba": ("Gift", "ہبہ"), "Wirasat": ("Inheritance", "وراثت"),
         "Rehn": ("Mortgage", "رہن")}
STATUS = ["Entered", "Fee paid", "Biometric verified", "Attested", "Rejected"]
FEES = {"fard_per_copy": 150, "mutation": 200, "stamp_duty_pct": 1.0, "cvt_pct": 1.0}   # illustrative only


# ---------------------------------------------------------------- state
def state() -> dict:
    if "arazi" not in st.session_state:
        reset()
    return st.session_state.arazi


def reset() -> None:
    gz = table("gazetteer.csv")
    st.session_state.arazi = {
        "parcels": parcels("parcel_truth").copy(),
        "owners": table("owner.csv").copy(),
        "holdings": table("khewat_owner.csv").copy(),
        "khewat": table("khewat.csv").copy(),
        "mauza": gz[gz.hadbast_no == 421].iloc[0].to_dict(),
        "mutations": [], "challans": [], "audit": [], "fards": 0,
        "next_intiqal": int(table("mutation_history.csv").intiqal_no.max()) + 1,
        "fees": dict(FEES)}


def now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(user: str, role: str, action: str, ref: str = "", detail: str = "") -> None:
    state()["audit"].append({"time": now(), "user": user, "role": role, "action": action, "ref": ref, "detail": detail})


# ---------------------------------------------------------------- record of rights
def khewat_record(k: int) -> dict:
    s = state()
    h = s["holdings"][s["holdings"].khewat_no == k].merge(s["owners"], on="owner_id", how="left")
    p = s["parcels"][s["parcels"].khewat_no == k].sort_values("khasra_no")
    total = float(p.record_area_m2.sum())
    owners = []
    for r in h.itertuples():
        sh = Fraction(int(r.share_num), int(r.share_den))
        owners.append({"owner_id": int(r.owner_id), "name": r.name, "parentage": r.parentage,
                       "share": sh, "share_text": f"{sh.numerator}/{sh.denominator}",
                       "area_m2": total * float(sh), "area": kanal_marla(total * float(sh))})
    kh = s["khewat"][s["khewat"].khewat_no == k]
    pending = [m for m in s["mutations"] if m["khewat"] == k and m["status"] not in ("Attested", "Rejected")]
    return {"khewat": k, "khatauni": int(kh.khatauni_no.iloc[0]) if len(kh) else k,
            "cultivation": kh.cultivation.iloc[0] if len(kh) else "Khud kasht", "owners": owners,
            "khasras": [{"khasra": r.khasra_no, "area_m2": float(r.record_area_m2), "area": kanal_marla(r.record_area_m2),
                         "land_use": r.land_use, "crop": r.crop} for r in p.itertuples()],
            "total_m2": total, "total": kanal_marla(total), "pending": pending}


def find_owner(name: str) -> pd.DataFrame:
    s = state()
    hits = s["owners"][s["owners"].name.str.contains(name.strip(), case=False, na=False)] if name.strip() else s["owners"].iloc[:0]
    return hits.merge(s["holdings"], on="owner_id")[["owner_id", "name", "parentage", "khewat_no"]]


# ---------------------------------------------------------------- fees
def mutation_fees(kind: str, value: float) -> dict:
    f = state()["fees"]
    lines = {"Mutation fee": f["mutation"]}
    if kind == "Bay":
        lines["Stamp duty"] = round(value * f["stamp_duty_pct"] / 100)
        lines["Capital value tax"] = round(value * f["cvt_pct"] / 100)
    elif kind == "Hiba":
        lines["Stamp duty"] = round(value * f["stamp_duty_pct"] / 100)
    return {**lines, "Total": sum(lines.values())}


def new_challan(purpose: str, payer: str, lines: dict, ref: str) -> dict:
    s = state()
    c = {"no": f"CH-{dt.date.today():%y%m%d}-{len(s['challans']) + 1:04d}", "purpose": purpose, "payer": payer,
         "lines": lines, "ref": ref, "issued": now(), "paid": False}
    s["challans"].append(c)
    return c


# ---------------------------------------------------------------- intiqal
def enter_mutation(kind: str, khewat: int, seller_id: int, buyers: list[dict], share_of_seller: Fraction,
                   value: float, khasra: str | None, user: str) -> dict:
    s = state()
    no = s["next_intiqal"]
    s["next_intiqal"] += 1
    seller = s["owners"][s["owners"].owner_id == seller_id].iloc[0]
    fees = mutation_fees(kind, value)
    m = {"no": no, "type": kind, "khewat": khewat, "seller_id": seller_id,
         "seller": f"{seller['name']} {seller['parentage']}", "buyers": buyers, "share": share_of_seller,
         "value": value, "khasra": khasra, "status": "Entered", "entered": now(), "fees": fees,
         "biometric": {}, "history": [(now(), user, "Entered")], "result": ""}
    m["challan"] = new_challan(f"Intiqal {no} ({TYPES[kind][0]})",
                               ", ".join(b["name"] for b in buyers) if kind in ("Bay", "Hiba") else m["seller"],
                               fees, f"INT-{no}")["no"]
    s["mutations"].append(m)
    log(user, "Counter operator", "Mutation entered", f"INT-{no}",
        f"{TYPES[kind][0]}, khewat {khewat}, {m['seller']} → {', '.join(b['name'] for b in buyers)}")
    return m


def pay(m: dict, user: str) -> None:
    c = next(c for c in state()["challans"] if c["no"] == m["challan"])
    c["paid"] = True
    c["paid_at"] = now()
    m["status"] = "Fee paid"
    m["history"].append((now(), user, "Fee paid"))
    log(user, "Counter operator", "Challan paid (simulated bank)", c["no"], f"Rs {c['lines']['Total']:,}")


def biometric(m: dict, party: str, ok: bool, user: str) -> float:
    score = int(hashlib.sha1(f"{m['no']}{party}".encode()).hexdigest()[:4], 16) / 65535 * .08 + (.91 if ok else .3)
    m["biometric"][party] = round(score, 3)
    passed = score >= .85
    log(user, "Counter operator", "Biometric " + ("matched" if passed else "FAILED") + " (simulated)",
        f"INT-{m['no']}", f"{party}: score {score:.3f}")
    need = ["seller"] + ([] if m["type"] in ("Wirasat", "Rehn") else ["buyer"])
    if all(m["biometric"].get(p, 0) >= .85 for p in need):
        m["status"] = "Biometric verified"
        m["history"].append((now(), user, "Biometric verified"))
    return score


def reject(m: dict, reason: str, user: str) -> None:
    m["status"] = "Rejected"
    m["result"] = reason
    m["history"].append((now(), user, f"Rejected: {reason}"))
    log(user, "Revenue officer", "Mutation rejected", f"INT-{m['no']}", reason)


def attest(m: dict, user: str) -> str:
    """Apply the mutation to the record of rights (and, for a khasra transfer, to the map)."""
    s = state()
    hold, own = s["holdings"], s["owners"]
    new_ids = []
    for b in m["buyers"]:
        oid = int(own.owner_id.max()) + 1
        own.loc[len(own)] = [oid, b["name"], b["parentage"]]
        new_ids.append(oid)
        own = s["owners"]
    k = m["khewat"]
    if m["type"] == "Rehn":
        s["khewat"].loc[s["khewat"].khewat_no == k, "cultivation"] += f" · Mortgaged (rehn) to {m['buyers'][0]['name']}, INT-{m['no']}"
        result = f"Mortgage noted on khewat {k}; ownership unchanged."
    elif m["khasra"]:
        result = _transfer_khasra(m, new_ids)
    else:
        idx = hold.index[(hold.khewat_no == k) & (hold.owner_id == m["seller_id"])][0]
        seller_share = Fraction(int(hold.at[idx, "share_num"]), int(hold.at[idx, "share_den"]))
        moved = seller_share * m["share"]
        rest = seller_share - moved
        if rest == 0:
            hold.drop(index=idx, inplace=True)
        else:
            hold.loc[idx, ["share_num", "share_den"]] = [rest.numerator, rest.denominator]
        each = moved / len(new_ids)
        for oid in new_ids:
            hold.loc[hold.index.max() + 1] = [k, oid, each.numerator, each.denominator]
        result = (f"{m['seller']}: {_f(seller_share)} → {_f(rest)} of khewat {k}; "
                  + ", ".join(f"{b['name']} gets {_f(each)}" for b in m["buyers"]))
    s["holdings"] = hold.reset_index(drop=True) if isinstance(hold, pd.DataFrame) else hold
    m["status"] = "Attested"
    m["result"] = result
    m["attested"] = now()
    m["history"].append((now(), user, "Attested"))
    log(user, "Revenue officer", "Mutation attested, record updated", f"INT-{m['no']}", result)
    return result


def _transfer_khasra(m: dict, new_ids: list[int]) -> str:
    """Partition a khasra (Shapely mutation engine) and move the new part to a new khewat for the buyer(s)."""
    s = state()
    p = s["parcels"]
    row = p[p.khasra_no == m["khasra"]].iloc[0]
    share = float(m["share"])
    kids = me.split_by_area(row.geometry, [share, 1 - share]) if share < 1 else [row.geometry]
    names = me.next_khasra_numbers(m["khasra"], p.khasra_no.tolist(), len(kids)) if share < 1 else [m["khasra"]]
    new_kh = int(s["khewat"].khewat_no.max()) + 1
    s["khewat"].loc[len(s["khewat"])] = [new_kh, new_kh, "Khud kasht"]
    base = p[p.khasra_no == m["khasra"]].drop(columns="geometry").iloc[0].to_dict()
    rows = []
    for i, (g, n) in enumerate(zip(kids, names)):
        rows.append({**base, "khasra_no": n, "pid": f"{base['pid']}-{i + 1}", "khewat_no": new_kh if i == 0 else base["khewat_no"],
                     "record_area_m2": round(g.area, 2), "valid_from": str(dt.date.today()), "geometry": g})
    s["parcels"] = gpd.GeoDataFrame(pd.concat([p[p.khasra_no != m["khasra"]], gpd.GeoDataFrame(rows, crs=p.crs)],
                                              ignore_index=True), crs=p.crs)
    each = Fraction(1, len(new_ids))
    for oid in new_ids:
        h = s["holdings"]
        h.loc[h.index.max() + 1] = [new_kh, oid, each.numerator, each.denominator]
    m["new_khasras"] = names
    m["new_khewat"] = new_kh
    return (f"Khasra {m['khasra']} partitioned: {names[0]} ({kanal_marla(kids[0].area)}) to new khewat {new_kh} "
            + (f"for the buyer(s); {names[1]} ({kanal_marla(kids[1].area)}) stays in khewat {m['khewat']}." if len(names) > 1
               else "for the buyer(s)."))


def _f(x: Fraction) -> str:
    return f"{x.numerator}/{x.denominator}" if x else "0"


# ---------------------------------------------------------------- PDFs
class Doc(FPDF):
    def __init__(self, title_en: str, title_ur: str, ref: str):
        super().__init__(format="A4")
        self.add_font("dv", "", FONTS / "DejaVuSans.ttf")
        self.add_font("dv", "B", FONTS / "DejaVuSans-Bold.ttf")
        self.add_font("nq", "", FONTS / "NotoNaskhArabic-400.ttf")
        self.add_font("nq", "B", FONTS / "NotoNaskhArabic-700.ttf")
        self.set_fallback_fonts(["nq"])
        self.set_text_shaping(True)
        self.t_en, self.t_ur, self.ref = title_en, title_ur, ref
        self.set_auto_page_break(True, 22)
        self.add_page()

    def header(self):
        with self.rotation(35, 105, 150):
            self.set_font("dv", "B", 46)
            self.set_text_color(232, 236, 240)
            self.text(18, 165, "SPECIMEN · DEMO")
        self.set_fill_color(57, 73, 171)
        self.rect(0, 0, 210, 4, "F")
        self.set_text_color(18, 38, 58)
        self.set_font("dv", "B", 15)
        self.set_xy(12, 9)
        self.cell(120, 8, self.t_en)
        self.set_font("nq", "B", 15)
        self.set_xy(110, 7)
        self.cell(88, 10, self.t_ur, align="R")
        self.set_font("dv", "", 8.5)
        self.set_text_color(91, 107, 115)
        self.set_xy(12, 18)
        self.cell(0, 5, f"Test-GeoStack demo · {self.ref} · generated {now()}")
        self.ln(9)

    def footer(self):
        self.set_y(-18)
        self.set_font("dv", "", 7.5)
        self.set_text_color(194, 65, 45)
        self.multi_cell(0, 3.6, "SPECIMEN for a GIS developer portfolio. Synthetic data: no real person, parcel or record. "
                                "Not a land record, not valid for any purpose, and not issued by or affiliated with PLRA "
                                "or any government body. Fees are illustrative, not an official tariff.", align="C")

    def kv(self, rows: list[tuple[str, str, str]]):
        for en, ur, v in rows:
            self.set_font("dv", "", 9)
            self.set_text_color(91, 107, 115)
            self.cell(42, 6.5, en)
            self.set_font("nq", "", 10)
            self.cell(30, 6.5, ur, align="R")
            self.set_font("dv", "B", 9.5)
            self.set_text_color(18, 38, 58)
            self.cell(0, 6.5, "   " + str(v), new_x="LMARGIN", new_y="NEXT")

    def table(self, head: list[str], rows: list[list], widths: list[float]):
        self.set_font("dv", "B", 8.5)
        self.set_fill_color(234, 238, 246)
        self.set_text_color(18, 38, 58)
        for h, w in zip(head, widths):
            self.cell(w, 7, h, border=1, fill=True)
        self.ln()
        self.set_font("dv", "", 8.5)
        for r in rows:
            for v, w in zip(r, widths):
                self.cell(w, 6.5, str(v), border=1)
            self.ln()

    def section(self, en: str, ur: str):
        self.ln(3)
        self.set_font("dv", "B", 11)
        self.set_text_color(57, 73, 171)
        self.cell(110, 7, en)
        self.set_font("nq", "B", 11)
        self.cell(0, 7, ur, align="R", new_x="LMARGIN", new_y="NEXT")


def fard_pdf(rec: dict, applicant: str, purpose: str) -> tuple[bytes, str]:
    s = state()
    s["fards"] += 1
    ref = f"FARD-DEMO-{dt.date.today():%y%m%d}-{s['fards']:04d}"
    mz = s["mauza"]
    d = Doc("Fard-e-Malkiat (record of rights)", "فرد ملکیت - نمونہ", ref)
    d.kv([("Mauza", "موضع", f"{mz['mauza']} (hadbast {int(mz['hadbast_no'])})"),
          ("Tehsil / District", "تحصیل / ضلع", f"{mz['tehsil']} / {mz['district']}"),
          ("Khewat / Khatauni", "کھیوٹ / کھتونی", f"{rec['khewat']} / {rec['khatauni']}"),
          ("Cultivation", "کاشت", rec["cultivation"]),
          ("Total area", "کل رقبہ", f"{rec['total']} ({rec['total_m2']:,.0f} m²)"),
          ("Applicant / purpose", "درخواست گزار", f"{applicant} · {purpose}")])
    d.section("Owners and shares", "مالکان اور حصے")
    d.table(["Owner", "Parentage", "Share", "Share area"],
            [[o["name"], o["parentage"], o["share_text"], o["area"]] for o in rec["owners"]], [52, 52, 26, 56])
    d.section("Khasras", "خسرہ نمبرات")
    d.table(["Khasra", "Area", "Area (m²)", "Land use", "Crop"],
            [[k["khasra"], k["area"], f"{k['area_m2']:,.0f}", k["land_use"], k["crop"]] for k in rec["khasras"]],
            [30, 48, 30, 38, 40])
    if rec["pending"]:
        d.section("Pending mutations on this khewat", "زیر التوا انتقالات")
        d.set_font("dv", "", 9)
        for m in rec["pending"]:
            d.cell(0, 6, f"Intiqal {m['no']} · {TYPES[m['type']][0]} · {m['status']}", new_x="LMARGIN", new_y="NEXT")
    d.ln(4)
    d.set_font("dv", "", 9)
    d.set_text_color(18, 38, 58)
    d.cell(0, 6, f"Fee (illustrative): Rs {s['fees']['fard_per_copy']:,}   ·   Verification code: "
                 f"{hashlib.sha1(ref.encode()).hexdigest()[:10].upper()}", new_x="LMARGIN", new_y="NEXT")
    return bytes(d.output()), ref


def challan_pdf(c: dict) -> bytes:
    d = Doc("Fee challan (demo)", "چالان فارم - نمونہ", c["no"])
    d.kv([("Challan no.", "چالان نمبر", c["no"]), ("Purpose", "مقصد", c["purpose"]), ("Payer", "ادا کنندہ", c["payer"]),
          ("Issued", "تاریخ اجرا", c["issued"]),
          ("Status", "حیثیت", f"PAID (simulated) {c.get('paid_at', '')}" if c["paid"] else "Unpaid")])
    d.section("Amounts (illustrative)", "رقوم")
    d.table(["Head", "Rs"], [[k, f"{v:,}"] for k, v in c["lines"].items()], [120, 50])
    return bytes(d.output())


def mutation_pdf(m: dict) -> bytes:
    d = Doc(f"Intiqal {m['no']} ({TYPES[m['type']][0]})", f"انتقال {TYPES[m['type']][1]} - نمونہ", f"INT-{m['no']}")
    d.kv([("Khewat", "کھیوٹ", m["khewat"]), ("From", "منتقل کنندہ", m["seller"]),
          ("To", "منتقل الیہ", ", ".join(f"{b['name']} {b['parentage']}" for b in m["buyers"])),
          ("Share / khasra", "حصہ / خسرہ", f"{_f(m['share'])} of the seller's share" if not m["khasra"]
           else f"{_f(m['share'])} of khasra {m['khasra']}"),
          ("Declared value", "مالیت", f"Rs {m['value']:,.0f}"), ("Status", "حیثیت", m["status"]),
          ("Result", "نتیجہ", m["result"] or "–")])
    d.section("History", "کارروائی")
    d.table(["Time", "By", "Step"], [list(h) for h in m["history"]], [45, 55, 86])
    d.section("Biometric (simulated)", "بائیو میٹرک")
    d.table(["Party", "Match score"], [[k, v] for k, v in m["biometric"].items()] or [["–", "–"]], [60, 40])
    return bytes(d.output())
