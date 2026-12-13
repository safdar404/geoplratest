"""Share, generate and download: the panel shown when a task finishes.

    params = {"k": khasra, ...}                      # the inputs that reproduce the result
    task_actions("Taqseem of 41//8", summary, tables={...}, geo={...}, map_key="split_41_8", params=params)

Share gives a link that reopens the page with the same inputs (read back with qp()), plus WhatsApp, e-mail,
LinkedIn and X. Generate builds a stand-alone HTML report (summary, tables, the interactive map). Download
gives everything in one ZIP: report, map, CSV tables, GeoJSON layers and a JSON summary.
"""
from __future__ import annotations

import html
import io
import json
import zipfile
from datetime import datetime
from urllib.parse import quote, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

import geopandas as gpd
import pandas as pd
import streamlit as st

from gisapp.common import ROOT

AUTHOR = "Muhammad Safdar"
TZ = ZoneInfo("Asia/Karachi")
PUBLIC_URL = "https://geoplratest.streamlit.app"


def qp(key: str, default, cast=None):
    """Read an input back from the share link (?key=value); fall back to the default."""
    raw = st.query_params.get(key)
    if raw is None:
        return default
    try:
        return (cast or type(default))(raw)
    except (TypeError, ValueError):
        return default


def share_link(params: dict | None) -> str:
    try:
        url = st.context.url or PUBLIC_URL
    except Exception:  # noqa: BLE001 - outside a browser session (tests)
        url = PUBLIC_URL
    parts = urlsplit(url)
    query = urlencode({k: v for k, v in (params or {}).items() if v is not None})
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def _slug(text: str) -> str:
    out = "".join(c.lower() if c.isalnum() else "_" for c in text)
    return "_".join(p for p in out.split("_") if p)[:60] or "task"


def _logo() -> str:
    return (ROOT / "gisapp" / "assets" / "logo.svg").read_text()


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:,.2f}"
    if isinstance(v, int):
        return f"{v:,}"
    return html.escape(str(v))


def build_report(task: str, summary: dict, tables: dict, map_html: str | None, link: str, notes: str = "") -> str:
    now = datetime.now(TZ).strftime("%d %b %Y, %H:%M PKT")
    cards = "".join(f"<div class='card'><span>{html.escape(str(k))}</span><b>{_fmt(v)}</b></div>" for k, v in summary.items())
    tbls = ""
    for name, df in (tables or {}).items():
        if df is None or len(df) == 0:
            continue
        shown = df.drop(columns="geometry", errors="ignore").head(300)
        more = f"<p class='muted'>First 300 of {len(df):,} rows; all rows are in the ZIP download.</p>" if len(df) > 300 else ""
        tbls += f"<h2>{html.escape(name)}</h2>{shown.to_html(index=False, border=0, classes='tbl', na_rep='')}{more}"
    mp = (f"<h2>Interactive map</h2><iframe class='map' srcdoc=\"{html.escape(map_html, quote=True)}\"></iframe>"
          if map_html else "")
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(task)} · Test-GeoStack report</title>
<style>
 body{{margin:0;background:#0a0e17;color:#e7ecf3;font:14px/1.55 Inter,Segoe UI,system-ui,sans-serif}}
 .wrap{{max-width:1180px;margin:0 auto;padding:28px 28px 60px}}
 header{{display:flex;justify-content:space-between;align-items:center;gap:16px;border-bottom:1px solid #25324a;padding-bottom:16px}}
 header svg{{height:54px;width:auto}}
 .meta{{text-align:right;color:#98a3b6;font-size:12.5px}} .meta b{{color:#e7ecf3}}
 h1{{font:italic 400 38px 'Instrument Serif',Georgia,serif;margin:22px 0 4px;background:linear-gradient(90deg,#5eead4,#38bdf8,#a78bfa,#f472b6);
     -webkit-background-clip:text;background-clip:text;color:transparent}}
 h2{{font:italic 400 24px 'Instrument Serif',Georgia,serif;color:#5eead4;margin:30px 0 10px}}
 .muted{{color:#98a3b6}} a{{color:#38bdf8}}
 .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:18px}}
 .card{{background:linear-gradient(160deg,#121a28,#0e1420);border:1px solid #25324a;border-radius:14px;padding:12px 14px}}
 .card span{{display:block;color:#98a3b6;font-size:11px;text-transform:uppercase;letter-spacing:.06em}}
 .card b{{display:block;color:#5eead4;font-size:22px;font-weight:600;margin-top:4px}}
 .tbl{{width:100%;border-collapse:collapse;font-size:12.5px;background:#121a28;border-radius:12px;overflow:hidden}}
 .tbl th{{background:#172133;color:#98a3b6;text-align:left;padding:8px 10px;font-weight:600}}
 .tbl td{{padding:7px 10px;border-top:1px solid #1c2638}}
 .map{{width:100%;height:640px;border:1px solid #25324a;border-radius:14px;background:#121a28}}
 .bar{{display:flex;gap:10px;margin-top:14px;flex-wrap:wrap}}
 .bar button,.bar a{{background:linear-gradient(90deg,#5eead4,#38bdf8);color:#04201c;border:0;border-radius:9px;padding:7px 12px;
   font:600 13px Inter,sans-serif;cursor:pointer;text-decoration:none}}
 footer{{margin-top:40px;color:#98a3b6;font-size:12px;border-top:1px solid #25324a;padding-top:12px}}
 @media print{{body{{background:#fff;color:#111}} .bar{{display:none}} .card,.tbl{{background:#fff}} .tbl td{{border-color:#ddd}}
   .map{{display:none}} h1{{color:#0f766e;-webkit-text-fill-color:#0f766e}}}}
</style></head><body><div class="wrap">
<header>{_logo()}<div class="meta">Prepared by <b>{AUTHOR}</b><br>{now}<br>Synthetic data · not affiliated with PLRA</div></header>
<h1>{html.escape(task)}</h1>
<p class="muted">Generated by Test-GeoStack. <a href="{html.escape(link)}">Open this result in the live app</a> with the same inputs.</p>
<div class="bar"><button onclick="window.print()">🖨 Print or save as PDF</button>
 <a href="{html.escape(link)}" target="_blank">🔗 Open in the app</a></div>
<div class="cards">{cards}</div>
{f"<p style='margin-top:16px'>{html.escape(notes)}</p>" if notes else ""}
{mp}{tbls}
<footer>Test-GeoStack · GIS developer portfolio of {AUTHOR} · github.com/safdar404/geoplratest · safdar404.github.io</footer>
</div></body></html>"""


def build_zip(task: str, summary: dict, tables: dict, geo: dict, map_html: str | None, report: str, link: str,
              extra: dict | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("report.html", report)
        if map_html:
            z.writestr("map.html", map_html)
        z.writestr("summary.json", json.dumps({"task": task, "author": AUTHOR, "link": link,
                                               "created": datetime.now(TZ).isoformat(timespec="seconds"),
                                               "summary": summary}, indent=2, default=str))
        for name, df in (tables or {}).items():
            if df is not None:
                z.writestr(f"tables/{_slug(name)}.csv", df.drop(columns="geometry", errors="ignore").to_csv(index=False))
        for name, g in (geo or {}).items():
            if g is not None and len(g):
                z.writestr(f"layers/{_slug(name)}.geojson", gpd.GeoDataFrame(g).to_crs(4326).to_json())
        for name, data in (extra or {}).items():
            z.writestr(name, data)
        z.writestr("README.txt", f"{task}\nPrepared by {AUTHOR} with Test-GeoStack.\nOpen report.html in a browser; "
                                 f"layers/*.geojson open in QGIS or ArcGIS Pro (EPSG:4326).\nReproduce: {link}\n")
    return buf.getvalue()


def task_actions(task: str, summary: dict, tables: dict | None = None, geo: dict | None = None,
                 map_key: str | None = None, params: dict | None = None, notes: str = "",
                 extra: dict | None = None, key: str | None = None) -> None:
    """The 'task complete' panel: Generate report · Download all (ZIP) · Share."""
    key = key or _slug(task)
    link = share_link(params)
    map_html = st.session_state.get("_gs_maps", {}).get(map_key) if map_key else None
    report = build_report(task, summary, tables or {}, map_html, link, notes)
    text = f"{task}: " + ", ".join(f"{k} {_fmt(v)}" for k, v in list(summary.items())[:4])
    with st.container(border=True):
        st.markdown(f"##### ✅ Task complete · {task}")
        c1, c2, c3, c4 = st.columns([1.15, 1.15, 0.9, 2.8])
        c1.download_button("📄 Generate report", report, f"{_slug(task)}_report.html", "text/html", type="primary",
                           key=f"rep-{key}", help="Stand-alone HTML report: summary, tables and the interactive map. "
                                                  "Use its Print button to save as PDF.", width="stretch")
        c2.download_button("🗜 Download all", build_zip(task, summary, tables or {}, geo or {}, map_html, report, link, extra),
                           f"{_slug(task)}.zip", "application/zip", key=f"zip-{key}", width="stretch",
                           help="ZIP: report, map, CSV tables, GeoJSON layers, summary.json")
        with c3.popover("🔗 Share", width="stretch"):
            st.markdown("**Link to this result** (opens the page with the same inputs)")
            st.code(link, language=None, wrap_lines=True)
            a, b = st.columns(2)
            a.link_button("WhatsApp", "https://wa.me/?text=" + quote(f"{text}\n{link}"), width="stretch")
            b.link_button("E-mail", f"mailto:?subject={quote('Test-GeoStack: ' + task)}&body={quote(text + chr(10) + link)}",
                          width="stretch")
            a.link_button("LinkedIn", "https://www.linkedin.com/sharing/share-offsite/?url=" + quote(link, safe=""), width="stretch")
            b.link_button("X", "https://twitter.com/intent/tweet?text=" + quote(text) + "&url=" + quote(link, safe=""), width="stretch")
            st.caption("Summary to paste:")
            st.code(text, language=None, wrap_lines=True)
        c4.caption(" · ".join(f"**{k}** {_fmt(v)}" for k, v in summary.items()))
