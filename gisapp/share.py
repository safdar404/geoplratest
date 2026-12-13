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
 body{{margin:0;background:#F4F6F5;color:#12263A;font:14.5px/1.6 'Public Sans','Segoe UI',system-ui,sans-serif}}
 header{{background:#12263A;color:#E3EAE8}}
 header .in{{max-width:1180px;margin:0 auto;padding:18px 28px;display:flex;justify-content:space-between;align-items:center;gap:16px}}
 header svg{{height:52px;width:auto}}
 .meta{{text-align:right;font-size:12.5px;color:#A9BCC6}} .meta b{{color:#fff}}
 .wrap{{max-width:1180px;margin:0 auto;padding:26px 28px 60px}}
 h1{{font-size:30px;line-height:1.2;margin:4px 0 6px;font-weight:700}}
 h2{{font-size:19px;margin:30px 0 10px;font-weight:650;padding-bottom:6px;border-bottom:1px solid #DCE3E0}}
 .muted{{color:#5B6B73}} a{{color:#0B7A75}}
 .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:18px}}
 .card{{background:#fff;border:1px solid #DCE3E0;border-radius:8px;padding:12px 14px}}
 .card span{{display:block;color:#5B6B73;font-size:12.5px}}
 .card b{{display:block;color:#12263A;font-size:21px;font-weight:650;margin-top:2px;font-variant-numeric:tabular-nums}}
 .tbl{{width:100%;border-collapse:collapse;font-size:13px;background:#fff;border:1px solid #DCE3E0}}
 .tbl th{{background:#EEF2F0;color:#12263A;text-align:left;padding:8px 10px;font-weight:600;border-bottom:1px solid #DCE3E0}}
 .tbl td{{padding:7px 10px;border-top:1px solid #EEF2F0;font-variant-numeric:tabular-nums}}
 .map{{width:100%;height:640px;border:1px solid #DCE3E0;border-radius:8px;background:#fff}}
 .bar{{display:flex;gap:10px;margin-top:14px;flex-wrap:wrap}}
 .bar button,.bar a{{background:#0B7A75;color:#fff;border:1px solid #0B7A75;border-radius:6px;padding:7px 14px;
   font:600 13px 'Public Sans',sans-serif;cursor:pointer;text-decoration:none}}
 .bar a{{background:#fff;color:#12263A;border-color:#DCE3E0}}
 footer{{margin-top:40px;color:#5B6B73;font-size:12px;border-top:1px solid #DCE3E0;padding-top:12px}}
 @media print{{body{{background:#fff}} .bar,.map{{display:none}} header{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}
</style></head><body>
<header><div class="in">{_logo()}<div class="meta">Prepared by <b>{AUTHOR}</b><br>{now}<br>Synthetic data, not affiliated with PLRA</div></div></header>
<div class="wrap">
<h1>{html.escape(task)}</h1>
<p class="muted">Generated by Test-GeoStack. <a href="{html.escape(link)}">Open this result in the live app</a> with the same inputs.</p>
<div class="bar"><button onclick="window.print()">Print or save as PDF</button>
 <a href="{html.escape(link)}" target="_blank">Open in the app</a></div>
<div class="cards">{cards}</div>
{f"<p style='margin-top:16px'>{html.escape(notes)}</p>" if notes else ""}
{mp}{tbls}
<footer>Test-GeoStack, the GIS developer portfolio of {AUTHOR}. Source: github.com/safdar404/geoplratest. Portfolio: safdar404.github.io</footer>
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
        st.markdown(f"##### Task complete: {task}")
        c1, c2, c3, c4 = st.columns([1.15, 1.15, 0.9, 2.8])
        c1.download_button("Generate report", report, f"{_slug(task)}_report.html", "text/html", type="primary", icon=":material/description:",
                           key=f"rep-{key}", help="Stand-alone HTML report: summary, tables and the interactive map. "
                                                  "Use its Print button to save as PDF.", width="stretch")
        c2.download_button("Download all (ZIP)", build_zip(task, summary, tables or {}, geo or {}, map_html, report, link, extra),
                           f"{_slug(task)}.zip", "application/zip", key=f"zip-{key}", width="stretch", icon=":material/folder_zip:",
                           help="ZIP: report, map, CSV tables, GeoJSON layers, summary.json")
        with c3.popover("Share", icon=":material/share:", width="stretch"):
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
        c4.markdown("<div class='gs-sum'>" + "".join(f"<span>{html.escape(str(k)[:1].upper() + str(k)[1:])}<b>{_fmt(v)}</b></span>" for k, v in summary.items()) + "</div>", unsafe_allow_html=True)
