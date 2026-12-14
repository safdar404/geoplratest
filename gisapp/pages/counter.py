import re
from fractions import Fraction

import pandas as pd
import streamlit as st

import gisapp.arazi as az
from gisapp.common import BRICK, WATER, add_highlight, add_parcels, base_map, fit_to, page_header, show_map, status

# ---------------------------------------------------------------- language
UR = st.toggle("اردو", key="lang_ur", help="Switch this page between English and Urdu")
T = {
    "title": ("Arazi counter: fard, intiqal and fees", "اراضی کاؤنٹر: فرد، انتقال اور فیس"),
    "role": ("Acting as", "بطور"), "op": ("Counter operator", "کاؤنٹر آپریٹر"), "ro": ("Revenue officer", "ریونیو آفیسر"),
    "user": ("Your name (shown in the audit log)", "آپ کا نام (آڈٹ لاگ میں)"),
    "t_fard": ("Fard", "فرد"), "t_new": ("New intiqal", "نیا انتقال"), "t_queue": ("Pending work", "زیر التوا کام"),
    "t_reg": ("Register and audit", "رجسٹر اور آڈٹ"), "t_fee": ("Fee schedule", "فیس شیڈول"),
    "search": ("Find an owner by name", "مالک کا نام تلاش کریں"), "khewat": ("Khewat", "کھیوٹ"),
    "owners": ("Owners and shares", "مالکان اور حصے"), "khasras": ("Khasras", "خسرہ نمبرات"),
    "applicant": ("Applicant name", "درخواست گزار کا نام"), "purpose": ("Purpose", "مقصد"),
    "issue": ("Issue fard (PDF)", "فرد جاری کریں"), "type": ("Mutation type", "انتقال کی قسم"),
    "seller": ("Transferor (owner on the khewat)", "منتقل کنندہ"), "buyers": ("Transferee(s)", "منتقل الیہ"),
    "share": ("Share of the transferor's holding to transfer", "منتقل ہونے والا حصہ"),
    "value": ("Declared value (Rs)", "اعلان شدہ مالیت (روپے)"), "enter": ("Enter mutation", "انتقال درج کریں"),
    "pending": ("Pending", "زیر التوا"), "pay": ("Mark challan paid (simulated bank)", "چالان ادا شدہ"),
    "attest": ("Attest and update the record", "تصدیق کریں اور ریکارڈ اپ ڈیٹ کریں"), "reject": ("Reject", "مسترد"),
    "reset": ("Reset the demo", "ڈیمو دوبارہ شروع کریں"),
}
t = lambda k: T[k][1 if UR else 0]  # noqa: E731
if UR:
    st.markdown("<style>[data-testid='stMain'] .stMarkdown p,[data-testid='stMain'] label p,[data-baseweb='tab'] p"
                "{font-family:'Noto Naskh Arabic','Public Sans',sans-serif}</style>"
                "<link href='https://fonts.googleapis.com/css2?family=Noto+Naskh+Arabic:wght@400;700&display=swap' rel='stylesheet'>",
                unsafe_allow_html=True)

page_header(t("title"), "Demo workflow", "fpdf2, HarfBuzz, Shapely, GeoPandas")
status("info", "Training demo on synthetic data. Documents are marked SPECIMEN; biometric checks and bank "
       "payments are simulated; fees are illustrative, not an official tariff. Not affiliated with PLRA. "
       "Your changes live in this browser session only.")

s = az.state()
c1, c2, c3 = st.columns([1.2, 2, 1])
role = c1.radio(t("role"), ["op", "ro"], format_func=t, horizontal=True)
ROLE = T[role][0]
user = c2.text_input(t("user"), "ARC demo operator" if role == "op" else "Revenue officer (demo)")
if c3.button(t("reset"), width="stretch"):
    az.reset()
    st.rerun()

if st.session_state.get("flash"):
    st.success(st.session_state.pop("flash"))
n_pending = sum(m["status"] not in ("Attested", "Rejected") for m in s["mutations"])
k = st.columns(5)
k[0].metric("Fards issued", s["fards"])
k[1].metric("Mutations entered", len(s["mutations"]))
k[2].metric("Pending", n_pending)
k[3].metric("Attested", sum(m["status"] == "Attested" for m in s["mutations"]))
k[4].metric("Fees collected (Rs)", f"{sum(c['lines']['Total'] for c in s['challans'] if c['paid']):,}")

LABELS = [f"📄 {t('t_fard')}", f"✍️ {t('t_new')}", f"⏳ {t('t_queue')} ({n_pending})", f"📚 {t('t_reg')}",
          f"💰 {t('t_fee')}"]
st.session_state.setdefault("counter_sec", 0)
if "goto_sec" in st.session_state:                     # set by an action; applied before the widget exists
    st.session_state.counter_sec = st.session_state.pop("goto_sec")
sec = st.segmented_control("Section", list(range(5)), format_func=lambda i: LABELS[i], key="counter_sec",
                           label_visibility="collapsed")
sec = 0 if sec is None else sec
khewats = sorted(s["holdings"].khewat_no.unique().tolist())


def khewat_map(kh: int, key: str, extra=None):
    m = base_map()
    add_parcels(m, s["parcels"], colour_by="land_use", fields=("khasra_no", "khewat_no", "land_use", "crop"))
    sel = s["parcels"][s["parcels"].khewat_no == kh]
    add_highlight(m, sel, WATER, f"Khewat {kh}", fields=["khasra_no", "khewat_no"])
    if extra is not None and not extra.empty:
        add_highlight(m, extra, BRICK, "Changed by the mutation", fields=["khasra_no", "khewat_no"])
    fit_to(m, sel if extra is None or extra.empty else extra, 0.8)
    m._gs_title = f"Khewat {kh}"
    show_map(m, key, downloads=False, height=480)


def owners_table(rec: dict) -> pd.DataFrame:
    return pd.DataFrame([{"Owner": o["name"], "Parentage": o["parentage"], "Share": o["share_text"], "Share area": o["area"]}
                         for o in rec["owners"]])


# ---------------------------------------------------------------- 1. fard
if sec == 0:
    a, b = st.columns([1, 1])
    q = a.text_input(t("search"), "Iqbal")
    hits = az.find_owner(q)
    if len(hits):
        a.dataframe(hits, hide_index=True, width="stretch", height=180)
    default = int(hits.khewat_no.iloc[0]) if len(hits) else khewats[0]
    kh = b.selectbox(t("khewat"), khewats, index=khewats.index(default))
    rec = az.khewat_record(kh)
    b.markdown(f"**{rec['total']}** · {len(rec['khasras'])} khasra(s) · {rec['cultivation']}")
    applicant = b.text_input(t("applicant"), rec["owners"][0]["name"] + " " + rec["owners"][0]["parentage"] if rec["owners"] else "")
    purpose = b.selectbox(t("purpose"), ["Personal record", "Bank loan", "Court case", "Sale or transfer", "Agricultural pass book"])
    left, right = st.columns([2, 3])
    with left:
        st.markdown(f"**{t('owners')}**")
        st.dataframe(owners_table(rec), hide_index=True, width="stretch")
        st.markdown(f"**{t('khasras')}**")
        st.dataframe(pd.DataFrame(rec["khasras"]).drop(columns="area_m2"), hide_index=True, width="stretch")
        if rec["pending"]:
            st.warning(f"{len(rec['pending'])} pending mutation(s) on this khewat; they are printed on the fard.")
        if st.button(t("issue"), type="primary"):
            pdf, ref = az.fard_pdf(rec, applicant, purpose)
            ch = az.new_challan("Fard copy", applicant, {"Fard copy": s["fees"]["fard_per_copy"],
                                                         "Total": s["fees"]["fard_per_copy"]}, ref)
            ch["paid"], ch["paid_at"] = True, az.now()
            az.log(user, ROLE, "Fard issued", ref, f"khewat {kh}, {purpose}, applicant {applicant}")
            st.session_state.last_fard = (pdf, ref)
            st.session_state.flash = f"Fard {ref} issued. Download it in the Fard tab."
            st.rerun()
        if st.session_state.get("last_fard"):
            pdf, ref = st.session_state.last_fard
            st.download_button(f"Download {ref}.pdf", pdf, f"{ref}.pdf", "application/pdf")
    with right:
        khewat_map(kh, f"fard_map_{kh}")

# ---------------------------------------------------------------- 2. new intiqal
if sec == 1:
    if role != "op":
        st.info("Mutations are entered at the counter. Switch **Acting as** to Counter operator.")
    else:
        a, b = st.columns(2)
        kind = a.selectbox(t("type"), list(az.TYPES), format_func=lambda x: f"{az.TYPES[x][0]} ({x}) · {az.TYPES[x][1]}")
        kh = a.selectbox(t("khewat"), khewats, key="mut_kh")
        rec = az.khewat_record(kh)
        a.dataframe(owners_table(rec), hide_index=True, width="stretch")
        seller = a.selectbox(t("seller"), [o["owner_id"] for o in rec["owners"]],
                             format_func=lambda i: next(f"{o['name']} {o['parentage']} ({o['share_text']})"
                                                        for o in rec["owners"] if o["owner_id"] == i))
        n_b = b.number_input("Number of " + ("heirs" if kind == "Wirasat" else "transferees" if kind != "Rehn" else "mortgagees"),
                             1, 6, 1 if kind != "Wirasat" else 2)
        buyers, cnic_ok = [], True
        for i in range(int(n_b)):
            x, y, z = b.columns([1.2, 1.2, 1])
            nm = x.text_input(f"Name {i + 1}", ["Bilal Ahmad", "Sana Bibi", "Usman Ali", "Hina Khan", "Tariq Mehmood", "Asma Noreen"][i],
                              key=f"bn{i}")
            pa = y.text_input(f"Parentage {i + 1}", ["s/o Nazir Ahmad", "d/o Nazir Ahmad", "s/o Akram", "d/o Rashid",
                                                     "s/o Bashir", "w/o Tariq"][i], key=f"bp{i}")
            cn = z.text_input(f"CNIC {i + 1} (made-up)", f"35202-00000{i:02d}-{i % 10}", key=f"bc{i}")
            cnic_ok &= bool(re.fullmatch(r"\d{5}-\d{7}-\d", cn))
            buyers.append({"name": nm.strip(), "parentage": pa.strip(), "cnic": "*****-*******-" + cn[-1:]})
        b.caption("Use made-up identity numbers only. Only the last digit is kept, masked, in the record.")
        sole = len(rec["owners"]) == 1
        khasra = None
        if kind in ("Bay", "Hiba") and sole and b.checkbox("Transfer part of a specific khasra (partition with the Shapely engine)"):
            khasra = b.selectbox("Khasra", [x["khasra"] for x in rec["khasras"]])
        pct = b.slider(t("share") if not khasra else "Share of the khasra to transfer (%)", 5, 100,
                       100 if kind == "Wirasat" else 50, 5)
        value = b.number_input(t("value"), 0, 500_000_000, 2_500_000 if kind in ("Bay", "Hiba") else 0, 50_000,
                               disabled=kind in ("Wirasat",))
        fees = az.mutation_fees(kind, value)
        b.markdown("**Fees (illustrative):** " + " · ".join(f"{k} Rs {v:,}" for k, v in fees.items()))
        problems = [p for p, bad in [("Enter every transferee's name and parentage", any(not x["name"] or not x["parentage"] for x in buyers)),
                                     ("CNIC format must be 12345-1234567-1", not cnic_ok),
                                     ("Pending mutation already on this owner's share",
                                      any(m["seller_id"] == seller for m in rec["pending"]))] if bad]
        for p in problems:
            b.error(p)
        if b.button(t("enter"), type="primary", disabled=bool(problems)):
            m = az.enter_mutation(kind, kh, seller, buyers, Fraction(pct, 100), float(value), khasra, user)
            st.session_state.goto_sec = 2
            st.session_state.flash = (f"Intiqal {m['no']} entered. Challan {m['challan']} issued for Rs {m['fees']['Total']:,}. "
                                      f"Next: payment and biometric verification in **{t('t_queue')}**.")
            st.rerun()

# ---------------------------------------------------------------- 3. pending work
if sec == 2:
    open_ = [m for m in s["mutations"] if m["status"] not in ("Attested", "Rejected")]
    if not open_:
        st.info("No pending mutations. Enter one in the **New intiqal** tab.")
    for m in open_:
        with st.container(border=True):
            h1, h2 = st.columns([3, 2])
            h1.markdown(f"### Intiqal {m['no']} · {az.TYPES[m['type']][0]} · {az.TYPES[m['type']][1]}")
            h1.markdown(f"Khewat **{m['khewat']}** · {m['seller']} → {', '.join(b['name'] + ' ' + b['parentage'] for b in m['buyers'])}  \n"
                        f"Share **{az._f(m['share'])}**" + (f" of khasra **{m['khasra']}**" if m["khasra"] else " of the transferor's holding")
                        + f" · value Rs {m['value']:,.0f}")
            step = az.STATUS.index(m["status"])
            h2.progress((step + 1) / 4, text=f"Step {step + 1} of 4: {m['status']}")
            c = next(c for c in s["challans"] if c["no"] == m["challan"])
            h2.download_button(f"Challan {c['no']} (PDF)", az.challan_pdf(c), f"{c['no']}.pdf", key=f"ch{m['no']}")
            if role == "op":
                if m["status"] == "Entered":
                    if st.button(f"{t('pay')} · Rs {c['lines']['Total']:,}", key=f"pay{m['no']}"):
                        az.pay(m, user)
                        st.rerun()
                elif m["status"] == "Fee paid":
                    parties = ["seller"] + ([] if m["type"] in ("Wirasat", "Rehn") else ["buyer"])
                    cols = st.columns(len(parties) * 2)
                    for i, p in enumerate(parties):
                        done = m["biometric"].get(p)
                        cols[i * 2].markdown(f"**{p.title()}** thumb: " + (f"{'✅' if done >= .85 else '❌'} {done:.3f}" if done else "not scanned"))
                        if cols[i * 2 + 1].button(f"Scan {p} (simulated)", key=f"bio{m['no']}{p}"):
                            az.biometric(m, p, True, user)
                            st.rerun()
                    if st.button("Simulate a failed scan", key=f"fail{m['no']}"):
                        az.biometric(m, "seller", False, user)
                        st.rerun()
                else:
                    st.info("Waiting for the revenue officer. Switch **Acting as** to Revenue officer to attest.")
            else:
                if m["status"] != "Biometric verified":
                    st.info(f"Not ready for attestation: {m['status']}. The counter must take the fee and verify thumbs first.")
                else:
                    r1, r2 = st.columns([1, 2])
                    if r1.button(t("attest"), key=f"att{m['no']}", type="primary"):
                        st.session_state.last_result = (m["no"], az.attest(m, user))
                        st.rerun()
                    reason = r2.text_input("Reason for rejection", "Share exceeds the transferor's holding", key=f"rr{m['no']}")
                    if r2.button(t("reject"), key=f"rej{m['no']}"):
                        az.reject(m, reason, user)
                        st.rerun()
    if st.session_state.get("last_result"):
        no, res = st.session_state.last_result
        st.success(f"Intiqal {no} attested. {res}")
        m = next(x for x in s["mutations"] if x["no"] == no)
        changed = s["parcels"][s["parcels"].khasra_no.isin(m.get("new_khasras", []))]
        khewat_map(m.get("new_khewat", m["khewat"]), f"after_{no}", changed)
        st.download_button(f"Intiqal {no} (PDF)", az.mutation_pdf(m), f"intiqal_{no}.pdf")

# ---------------------------------------------------------------- 4. register and audit
if sec == 3:
    st.subheader("Mutation register")
    if s["mutations"]:
        reg = pd.DataFrame([{"Intiqal": m["no"], "Type": az.TYPES[m["type"]][0], "Khewat": m["khewat"], "From": m["seller"],
                             "To": ", ".join(b["name"] for b in m["buyers"]), "Share": az._f(m["share"]),
                             "Khasra": m["khasra"] or "", "Status": m["status"], "Entered": m["entered"], "Result": m["result"]}
                            for m in s["mutations"]])
        st.dataframe(reg, hide_index=True, width="stretch")
        pick = st.selectbox("Intiqal document", [m["no"] for m in s["mutations"]])
        st.download_button(f"Download intiqal {pick} (PDF)", az.mutation_pdf(next(m for m in s["mutations"] if m["no"] == pick)),
                           f"intiqal_{pick}.pdf")
    else:
        st.caption("No mutations yet in this session.")
    st.subheader("Historic mutations (synthetic register)")
    st.dataframe(az.table("mutation_history.csv").sort_values("intiqal_no", ascending=False), hide_index=True,
                 width="stretch", height=220)
    st.subheader("Audit log")
    audit = pd.DataFrame(s["audit"] or [{"time": "", "user": "", "role": "", "action": "", "ref": "", "detail": ""}])
    st.dataframe(audit.iloc[::-1], hide_index=True, width="stretch")
    st.download_button("Download audit log (CSV)", audit.to_csv(index=False), "audit_log.csv", "text/csv")
    st.subheader("Challans")
    if s["challans"]:
        st.dataframe(pd.DataFrame([{"Challan": c["no"], "Purpose": c["purpose"], "Payer": c["payer"],
                                    "Rs": c["lines"]["Total"], "Paid": c["paid"], "Issued": c["issued"]} for c in s["challans"]]),
                     hide_index=True, width="stretch")

# ---------------------------------------------------------------- 5. fees
if sec == 4:
    st.markdown("Illustrative fee schedule for the demo. **Not an official tariff.** Change the values to see how the "
                "challans are calculated.")
    f = s["fees"]
    a, b, c, d = st.columns(4)
    f["fard_per_copy"] = a.number_input("Fard, per copy (Rs)", 0, 10_000, f["fard_per_copy"], 50)
    f["mutation"] = b.number_input("Mutation fee (Rs)", 0, 10_000, f["mutation"], 50)
    f["stamp_duty_pct"] = c.number_input("Stamp duty (% of value; sale, gift)", 0.0, 10.0, float(f["stamp_duty_pct"]), .5)
    f["cvt_pct"] = d.number_input("Capital value tax (% of value; sale)", 0.0, 10.0, float(f["cvt_pct"]), .5)
    st.dataframe(pd.DataFrame([{"Type": f"{v[0]} ({k})", **az.mutation_fees(k, 1_000_000)} for k, v in az.TYPES.items()]).fillna(0),
                 hide_index=True, width="stretch")
    st.caption("Fees for a declared value of Rs 1,000,000.")
