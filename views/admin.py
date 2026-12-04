"""NES Dashboard — Page 6 / Admin Performance.

INSTALASI
  Salin file ini ke views/admin.py pada proyek NES_Dashboard_Streamlit.
  Tidak perlu mengubah app.py: st.Page(admin.render, ...) sudah tersedia.

SUMBER
  st.session_state['nes_bundle'].offers (pipeline Excel yang sama dengan Page 1–5)
  st.session_state['nes_filters'] (filter global).

ATURAN
  - Satu baris = satu offer; admin kosong dikecualikan dari analisis per admin.
  - Entry Time valid: entry_valid=True, finite, dan >=0.
  - Sesuai NES: Entry Time <= NES_TARGET_HOURS (3 jam); terlambat: >3 jam.
  - Compliance Rate: jumlah sesuai / jumlah Entry Time valid * 100.
  - Status per admin: mayoritas sesuai (>50%), mayoritas tidak sesuai (<50%),
    seimbang (=50%); bukan standar resmi baru untuk kepatuhan admin.
  - Weekly heatmap selalu menampilkan persentase SESUAI NES, bukan kategori dominan.
  - Warna heatmap: >=90 hijau tua; 80–<90 hijau; >50–<80 hijau muda;
    =50 abu; 40–<50 merah muda; <40 merah. Missing = '—'.
  - Semua admin dan minggu tersedia; grafik/tabel dapat digulir.
  - Tabel tunggal: cari, filter, sort numerik, scrolling, seluruh baris,
    dan CSV. Interaksi tabel tidak mengubah KPI/grafik.
"""

from __future__ import annotations

from html import escape
import json
import math
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
import streamlit.components.v1 as components

from nes.metrics import filter_offers, month_name, previous_period_comparison
from nes.settings import NES_TARGET_HOURS
from nes.ui import empty_state


# -----------------------------------------------------------------------------
# 1. WARNA DAN GAYA (hanya Page 6)
# -----------------------------------------------------------------------------
NAVY = "#104E90"
NAVY_DARK = "#0B2D5E"
BLUE = "#10529A"
TEAL = "#176A70"
RED = "#E43C49"
INK = "#10254F"
GRID = "#E5ECF5"
TARGET = float(NES_TARGET_HOURS)

PAGE_CSS = r"""
<style>
.nes-ad-kpi,.nes-ad-heading,.nes-ad-insights,.nes-ad-note{font-family:Inter,'Segoe UI',Arial,sans-serif}
.nes-ad-kpi{box-sizing:border-box;min-height:110px;background:#fff;
 border:1px solid #BFD7F1;border-radius:15px;box-shadow:0 2px 6px #173F691B;
 padding:12px 13px;display:flex;align-items:center;gap:10px;min-width:0}
.nes-ad-kpi-icon{width:52px;height:52px;flex:0 0 52px;border-radius:50%;
 background:#E6F2FF;color:#0758A4;display:flex;align-items:center;justify-content:center}
.nes-ad-kpi-icon svg{width:29px;height:29px;fill:none;stroke:currentColor;
 stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}
.nes-ad-kpi-body{flex:1;min-width:0}
.nes-ad-kpi-label{font-size:13px;font-weight:850;color:#0A2257;line-height:1.15}
.nes-ad-kpi-value{font-size:28px;font-weight:850;color:#081C52;line-height:1.1;
 letter-spacing:-.5px;margin:3px 0;white-space:nowrap}
.nes-ad-kpi-sub{font-size:10px;color:#3B5675;font-weight:600;line-height:1.3}
.nes-ad-delta{flex:0 0 83px;max-width:83px;min-height:56px;border-radius:9px;
 padding:7px 5px;text-align:center;display:flex;flex-direction:column;justify-content:center;
 background:#EDF3FA;color:#416281}
.nes-ad-delta.good{background:#E5F7EC;color:#087846}
.nes-ad-delta.bad{background:#FFE7EA;color:#C92F42}
.nes-ad-delta strong{font-size:12px;font-weight:850;line-height:1.1}
.nes-ad-delta small{font-size:9px;color:#42607D;font-weight:650;line-height:1.2;margin-top:4px}
.nes-ad-heading{display:flex;align-items:flex-start;gap:10px;color:#091F56;min-width:0}
.nes-ad-heading svg{width:26px;height:26px;flex:0 0 26px;stroke:#0757A5;
 stroke-width:2.2;fill:none;stroke-linecap:round;stroke-linejoin:round}
.nes-ad-heading strong{display:block;font-size:16px;font-weight:850;line-height:1.15}
.nes-ad-heading small{display:block;font-size:10.5px;color:#385474;
 font-weight:600;line-height:1.3;margin-top:3px}
.st-key-nes_ad_volume_card,.st-key-nes_ad_entry_card,
.st-key-nes_ad_compliance_card,.st-key-nes_ad_heatmap_card,
.st-key-nes_ad_detail_card,.st-key-nes_ad_insights_card{
 box-sizing:border-box!important;background:#fff!important;
 border:1px solid #BFD7F1!important;border-radius:15px!important;
 box-shadow:0 2px 6px #173F691B!important;padding:9px 11px!important;
 min-width:0!important;overflow:visible!important}
.st-key-nes_ad_volume_card,.st-key-nes_ad_entry_card,
.st-key-nes_ad_compliance_card,.st-key-nes_ad_heatmap_card{min-height:0!important}
.st-key-nes_ad_detail_card,.st-key-nes_ad_insights_card{min-height:0!important}
.st-key-nes_ad_volume_card [data-testid='stVerticalBlock'],
.st-key-nes_ad_entry_card [data-testid='stVerticalBlock'],
.st-key-nes_ad_compliance_card [data-testid='stVerticalBlock'],
.st-key-nes_ad_heatmap_card [data-testid='stVerticalBlock'],
.st-key-nes_ad_detail_card [data-testid='stVerticalBlock']{gap:.3rem!important}
.st-key-nes_ad_volume_card [data-testid='stPlotlyChart'],
.st-key-nes_ad_compliance_card [data-testid='stPlotlyChart']{margin:0!important;padding:0!important}
.st-key-nes_ad_detail_card [data-testid='stDownloadButton'] button{
 min-height:34px!important;background:#F1F7FF!important;color:#0B3971!important;
 border:1px solid #BFD7F1!important;border-radius:8px!important;
 font-size:12px!important;font-weight:750!important}
.nes-ad-insights{display:grid;gap:8px;margin-top:12px}
.nes-ad-insight{display:flex;align-items:center;gap:12px;border-radius:12px;
 padding:12px 14px;min-height:95px}
.nes-ad-insight.blue{background:#DDEBFF}
.nes-ad-insight.gold{background:#FFF0C9}
.nes-ad-insight.pink{background:#FFE2E9}
.nes-ad-insight svg{width:34px;height:34px;flex:0 0 34px;fill:none;
 stroke:#0754A2;stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}
.nes-ad-insight.pink svg{stroke:#D92F42}
.nes-ad-insight strong{display:block;color:#102551;font-size:13px;font-weight:850}
.nes-ad-insight span{display:block;color:#263C5A;font-size:11px;
 line-height:1.38;font-weight:600;margin-top:3px}
.nes-ad-note{font-size:11px;color:#4C6683;line-height:1.4;margin:5px 2px 0}
@media(max-width:1350px){
 .nes-ad-kpi{padding:9px;gap:7px;min-height:103px}
 .nes-ad-kpi-icon{width:42px;height:42px;flex-basis:42px}
 .nes-ad-kpi-icon svg{width:25px;height:25px}
 .nes-ad-kpi-label{font-size:11px}.nes-ad-kpi-value{font-size:23px}
 .nes-ad-kpi-sub{font-size:9px}.nes-ad-delta{flex-basis:68px;max-width:68px}
 .nes-ad-delta strong{font-size:10px}.nes-ad-heading strong{font-size:14px}
}
</style>
"""

ICONS = {
    "people": '<circle cx="9" cy="7" r="3"/><path d="M3 21v-3c0-3 3-5 6-5s6 2 6 5v3M16 4a3 3 0 0 1 0 6M17 13c3 0 5 2 5 5v3"/>',
    "layers": '<path d="m12 2 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 17l9 5 9-5"/>',
    "bars": '<path d="M4 20v-6h3v6M11 20V9h3v11M18 20V4h3v16"/>',
    "clock": '<circle cx="12" cy="13" r="9"/><path d="M12 7v6l4 2M9 2h6"/>',
    "shield": '<path d="M12 2 21 6v6c0 5-3.5 8.3-9 10-5.5-1.7-9-5-9-10V6z"/><path d="m8 12 3 3 5-6"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 2v6M17 2v6M3 11h18M7 15h3M14 15h3"/>',
    "table": '<rect x="2" y="3" width="20" height="18" rx="2"/><path d="M2 9h20M8 9v12M2 15h20"/>',
    "bulb": '<path d="M9 18h6M10 22h4M9 14a7 7 0 1 1 6 0c-1.2 1-1.5 2-1.5 4h-3c0-2-.3-3-1.5-4Z"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/>',
    "warning": '<path d="m12 3 10 18H2L12 3Z"/><path d="M12 9v5M12 18h.01"/>',
}


def _svg(name: str) -> str:
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def _heading(icon: str, title: str, subtitle: str) -> str:
    return ('<div class="nes-ad-heading">' + _svg(icon) + '<div><strong>'
            + escape(title) + '</strong><small>' + escape(subtitle)
            + '</small></div></div>')


def _int(value: object) -> str:
    return f"{int(value):,}".replace(",", ".")


def _dec(value: object, digits: int = 2) -> str:
    if value is None or pd.isna(value) or not math.isfinite(float(value)):
        return "—"
    return f"{float(value):.{digits}f}".replace(".", ",")


def _pct(value: object) -> str:
    return "—" if value is None or pd.isna(value) else _dec(value, 2) + "%"


def _kpi(icon: str, label: str, value: str, subtitle: str,
         delta: tuple[str, str]) -> str:
    delta_text, tone = delta
    caption = "vs. periode sebelumnya" if delta_text != "—" else "pembanding tidak tersedia"
    return (f'<div class="nes-ad-kpi"><div class="nes-ad-kpi-icon">{_svg(icon)}</div>'
            f'<div class="nes-ad-kpi-body"><div class="nes-ad-kpi-label">{escape(label)}</div>'
            f'<div class="nes-ad-kpi-value">{escape(value)}</div>'
            f'<div class="nes-ad-kpi-sub">{escape(subtitle)}</div></div>'
            f'<div class="nes-ad-delta {escape(tone)}"><strong>{escape(delta_text)}</strong>'
            f'<small>{caption}</small></div></div>')


# -----------------------------------------------------------------------------
# 2. DATA: tanpa angka dummy, tanpa membulatkan sebelum klasifikasi NES
# -----------------------------------------------------------------------------
ADMIN_CANDIDATES = (
    "admin", "admin_name", "nama_admin", "admin_pic", "pic_admin",
    "administrator", "handled_by", "entry_admin", "admin_staff",
)


def _admin_column(offers: pd.DataFrame) -> str:
    # Toleransi perbedaan kapitalisasi dan spasi pada versi pipeline lokal.
    lookup = {re.sub(r"[\s_]+", "_", str(c).strip().lower()): c
              for c in offers.columns}
    for candidate in ADMIN_CANDIDATES:
        if candidate in lookup:
            return lookup[candidate]
    raise ValueError(
        "Kolom nama admin tidak ditemukan di data pipeline. "
        "Pastikan bundle.offers memiliki kolom 'admin' (atau 'admin_name')."
    )


def _bool_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(series):
        return series.fillna(False).astype(bool)
    return series.map(lambda x: str(x).strip().lower() in
                      {"true", "1", "yes", "y", "ya", "valid"}).fillna(False).astype(bool)


def _prepare(offers: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    required = {"entry_time_hours", "entry_valid", "month", "operational_week"}
    missing = sorted(required - set(offers.columns))
    if missing:
        raise ValueError("Kolom pipeline NES belum tersedia: " + ", ".join(missing))
    frame = offers.copy()
    col = _admin_column(frame)
    admin = frame[col].astype("string").str.strip()
    bad = admin.isna() | admin.str.lower().isin(
        ["", "nan", "none", "null", "-", "n/a", "tidak tersedia"]
    ).fillna(True)
    without_admin = int(bad.sum())
    frame = frame.loc[~bad].copy()
    frame["_admin"] = admin.loc[~bad].astype(str)
    hours = pd.to_numeric(frame["entry_time_hours"], errors="coerce")
    valid = (_bool_series(frame["entry_valid"]) & hours.notna()
             & np.isfinite(hours) & hours.ge(0))
    frame["_hours"] = hours.where(valid)
    frame["_valid"] = valid
    frame["_ok"] = valid & hours.le(TARGET)
    frame["_late"] = valid & hours.gt(TARGET)
    return frame, without_admin


def _summarize(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    columns = by + ["offers", "valid", "ok", "late", "avg", "compliance"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    result = frame.groupby(by, dropna=False, sort=False, observed=True).agg(
        offers=("_admin", "size"),
        valid=("_valid", "sum"),
        ok=("_ok", "sum"),
        late=("_late", "sum"),
        avg=("_hours", "mean"),
    ).reset_index()
    for col in ("offers", "valid", "ok", "late"):
        result[col] = result[col].astype(int)
    result["compliance"] = np.where(
        result["valid"] > 0,
        100 * result["ok"] / result["valid"].clip(lower=1),
        np.nan,
    )
    return result[columns]


def _admin_summary(frame: pd.DataFrame) -> pd.DataFrame:
    data = _summarize(frame, ["_admin"])
    if data.empty:
        return data
    return data.sort_values(["offers", "_admin"],
                            ascending=[False, True], kind="stable").reset_index(drop=True)


def _stats(frame: pd.DataFrame, summary: pd.DataFrame) -> dict:
    n_admin = len(summary)
    n_offers = len(frame)
    valid = int(frame["_valid"].sum())
    ok = int(frame["_ok"].sum())
    return {
        "admins": n_admin,
        "offers": n_offers,
        "per_admin": n_offers / n_admin if n_admin else np.nan,
        "valid": valid,
        "ok": ok,
        "late": int(frame["_late"].sum()),
        "compliance": 100 * ok / valid if valid else np.nan,
        "avg_hours": float(frame["_hours"].mean()) if valid else np.nan,
    }


def _previous_stats(all_offers: pd.DataFrame, filters: dict) -> dict | None:
    try:
        comparison = previous_period_comparison(all_offers, filters)
        if not comparison or not comparison.get("months"):
            return None
        previous = filter_offers(all_offers, {**filters, "months": comparison["months"]})
        if previous.empty:
            return None
        prev_frame, _ = _prepare(previous)
        if prev_frame.empty:
            return None
        return _stats(prev_frame, _admin_summary(prev_frame))
    except (KeyError, ValueError, TypeError):
        return None


def _delta(now: float, old: float | None, *, kind: str,
           higher_better: bool | None = True) -> tuple[str, str]:
    if old is None or not np.isfinite(now) or not np.isfinite(old):
        return "—", "neutral"
    diff = now - old
    if kind == "count":
        text = ("+" if diff > 0 else "−" if diff < 0 else "") + _int(abs(int(diff)))
    elif kind == "pp":
        text = _dec(abs(diff), 1) + " p.p."
    elif old != 0:
        text = _pct(abs(diff / old) * 100)
    else:
        return "—", "neutral"
    arrow = "↑ " if diff > 1e-9 else "↓ " if diff < -1e-9 else "→ "
    if abs(diff) <= 1e-9 or higher_better is None:
        tone = "neutral"
    else:
        tone = "good" if (diff > 0) == higher_better else "bad"
    return arrow + text, tone


def _period_label(month: object, week: object) -> str:
    try:
        m = month_name(str(month), short=True)
    except (KeyError, ValueError, TypeError):
        m = str(month)
    try:
        w = str(int(week))
    except (TypeError, ValueError):
        w = str(week)
    return f"{m} W{w}"


def _periods(frame: pd.DataFrame) -> list[tuple[str, object, object]]:
    """Unique (label, month, week), urut kronologis untuk label mingguan."""
    if frame.empty:
        return []
    periods = frame[["month", "operational_week"]].dropna().drop_duplicates().copy()
    periods["_month"] = periods["month"].astype(str)
    # Umumnya month='YYYY-MM'; fallback string tetap deterministik.
    parsed = pd.to_datetime(periods["_month"], errors="coerce")
    periods["_sortmonth"] = parsed.dt.strftime("%Y-%m").fillna(periods["_month"])
    periods["_week"] = pd.to_numeric(periods["operational_week"], errors="coerce")
    periods = periods.sort_values(["_sortmonth", "_week", "_month"], kind="stable")
    return [(_period_label(row.month, row.operational_week), row.month, row.operational_week)
            for row in periods.itertuples(index=False)]


def _weekly_summary(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(columns=["_admin", "month", "operational_week",
                                     "offers", "valid", "ok", "late", "avg", "compliance"])
    return _summarize(frame, ["_admin", "month", "operational_week"])


# -----------------------------------------------------------------------------
# 3. CHARTS PLOTLY (semua admin, tanpa top-N)
# -----------------------------------------------------------------------------
def _chart_style(fig: go.Figure, *, height: int = 270, width: int | None = None,
                 margins: dict | None = None) -> go.Figure:
    fig.update_layout(
        height=height, width=width, template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, Arial, sans-serif", color=INK, size=11),
        margin=margins or dict(l=100, r=40, t=15, b=42),
        hoverlabel=dict(bgcolor=NAVY_DARK, font=dict(color="white", size=11)),
        showlegend=False,
    )
    return fig


def _volume_figure(summary: pd.DataFrame) -> go.Figure:
    names = summary["_admin"].tolist()
    counts = summary["offers"].astype(int).tolist()
    share = [100 * v / sum(counts) if sum(counts) else 0 for v in counts]
    fig = go.Figure(go.Bar(
        x=counts, y=names, orientation="h", marker_color=BLUE,
        text=[_int(v) for v in counts], textposition="outside",
        textfont=dict(color=INK, size=11), cliponaxis=False,
        customdata=np.array(share).reshape(-1, 1),
        hovertemplate="%{y}<br>Offer: %{x:,.0f}<br>Kontribusi: %{customdata[0]:.1f}%<extra></extra>",
    ))
    max_x = max(counts) if counts else 1
    _chart_style(fig, height=max(190, 22 * len(names) + 85),
                 margins=dict(l=115, r=72, t=12, b=38))
    fig.update_layout(bargap=.26)
    fig.update_xaxes(title="Jumlah Offer", range=[0, max_x * 1.23],
                     gridcolor=GRID, zeroline=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
    return fig


def _entry_figure(summary: pd.DataFrame) -> go.Figure:
    names = summary["_admin"].tolist()
    avgs = summary["avg"].tolist()
    fig = go.Figure(go.Bar(x=avgs, y=names, orientation="h", marker_color=BLUE,
        text=[_dec(v) if pd.notna(v) else "" for v in avgs], textposition="outside", cliponaxis=False,
        customdata=summary["valid"].tolist(), hovertemplate="%{y}<br>Avg: %{x:.2f} jam<br>Offer valid: %{customdata}<extra></extra>", showlegend=False))
    _chart_style(fig, height=max(190, 22 * len(names) + 85), margins=dict(l=115,r=72,t=35,b=38))
    fig.add_vline(x=TARGET,line_color=RED,line_dash="dash")
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", line=dict(color=RED,dash="dash"),name="Target NES: 3 jam",hoverinfo="skip"))
    fig.update_layout(showlegend=True,legend=dict(orientation="h",y=1.1))
    fig.update_xaxes(title="Entry Time (jam)",rangemode="tozero")
    fig.update_yaxes(autorange="reversed",showgrid=False,automargin=True)
    return fig


def _compliance_figure(summary: pd.DataFrame) -> go.Figure:
    names = summary["_admin"].tolist()
    valid = summary["valid"].astype(int).tolist()
    ok = summary["ok"].astype(int).tolist()
    late = summary["late"].astype(int).tolist()
    ok_pct = [100 * o / v if v else 0 for o, v in zip(ok, valid)]
    late_pct = [100 * l / v if v else 0 for l, v in zip(late, valid)]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=ok_pct, y=names, orientation="h", name="≤3 jam (Sesuai NES)",
        marker_color="#245A96",
        text=[_pct(v) if n and v >= 12 else "" for v, n in zip(ok_pct, valid)],
        textposition="inside", insidetextanchor="middle",
        textfont=dict(color="white", size=11),
        customdata=np.array(list(zip(ok, valid))),
        hovertemplate="%{y}<br>Sesuai NES: %{customdata[0]:,.0f} dari %{customdata[1]:,.0f} offer valid<br>%{x:.1f}%<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=late_pct, y=names, orientation="h", name=">3 jam (Tidak Sesuai NES)",
        marker_color="#D5545A",
        text=[_pct(v) if n and v >= 12 else "" for v, n in zip(late_pct, valid)],
        textposition="inside", insidetextanchor="middle",
        textfont=dict(color="white", size=11),
        customdata=np.array(list(zip(late, valid))),
        hovertemplate="%{y}<br>Tidak Sesuai NES: %{customdata[0]:,.0f} dari %{customdata[1]:,.0f} offer valid<br>%{x:.1f}%<extra></extra>",
    ))
    _chart_style(fig, height=max(190, 22 * len(names) + 85),
                 margins=dict(l=115, r=22, t=43, b=40))
    fig.update_layout(barmode="stack", bargap=.28, showlegend=True,
                      legend=dict(orientation="h", x=.0, y=1.12, xanchor="left",
                                  font=dict(size=10)))
    fig.update_xaxes(title="Proporsi offer valid", range=[0, 100],
                     ticksuffix="%", dtick=20, gridcolor=GRID, zeroline=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
    return fig


def _scrollable_entry_html(fig: go.Figure) -> str:
    """Plotly mandiri di iframe: lebar mengikuti jumlah admin, scroll horizontal."""
    plot = pio.to_html(fig, full_html=False, include_plotlyjs=True,
                       config={"displaylogo": False, "displayModeBar": False,
                               "responsive": False})
    return ("<!doctype html><html lang='id'><head><meta charset='utf-8'><style>"
            "*{box-sizing:border-box}html,body{margin:0;padding:0;background:transparent}"
            ".scroll{width:100%;overflow:auto;max-height:560px;scrollbar-width:thin;"
            "padding-bottom:3px}.scroll>div{width:max-content}"
            "</style></head><body><div class='scroll'><div>" + plot
            + "</div></div></body></html>")


# -----------------------------------------------------------------------------
# 4. WEEKLY HEATMAP: HTML interaktif (sticky admin, sticky minggu, 2 arah scroll)
# -----------------------------------------------------------------------------
def _heat_color(rate: float | None) -> tuple[str, str]:
    if rate is None or pd.isna(rate):
        return "#F0F3F8", "#6B7D91"
    if rate >= 90:
        return "#176A70", "#FFFFFF"
    if rate >= 80:
        return "#78D4A5", "#103F39"
    if rate > 50:
        return "#D9F4D9", "#184B39"
    if rate == 50:
        return "#E6EAF0", "#3D536E"
    if rate >= 40:
        return "#F9C8D0", "#9D2434"
    return "#E43C49", "#FFFFFF"


def _heatmap_html(summary: pd.DataFrame, weekly: pd.DataFrame,
                  periods: list[tuple[str, object, object]]) -> str:
    # Urutan admin mengikuti Offer Volume; minggu kronologis.
    # Kolom _admin diawali underscore, sehingga akses via nama kolom aman.
    keyed = {}
    for _, row in weekly.iterrows():
        keyed[(str(row["_admin"]), str(row["month"]), str(row["operational_week"]))] = row

    ths = "".join(f'<th class="wk">{escape(label)}</th>' for label, _, _ in periods)
    lines = []
    for admin in summary["_admin"].tolist():
        cells = []
        for label, month, week in periods:
            item = keyed.get((str(admin), str(month), str(week)))
            rate = None if item is None or not int(item["valid"]) else float(item["compliance"])
            bg, fg = _heat_color(rate)
            if item is None:
                hover = f"{admin} | {label}: tidak ada offer"
            else:
                hover = (f"{admin} | {label} | Sesuai NES: {int(item['ok'])} | "
                         f"Tidak Sesuai NES: {int(item['late'])} | "
                         f"Offer valid: {int(item['valid'])} | "
                         f"Total offer: {int(item['offers'])} | "
                         f"Compliance: {_pct(rate)}")
            cells.append(
                f'<td class="cell" style="background:{bg};color:{fg}" '
                f'title="{escape(hover, quote=True)}">'
                f'{_pct(rate) if rate is not None else "—"}</td>'
            )
        lines.append(f'<tr><th class="admin" title="{escape(str(admin), quote=True)}">'
                     f'{escape(str(admin))}</th>{"".join(cells)}</tr>')

    legend = [
        ("#176A70", "≥90%", "Mayoritas sangat sesuai"),
        ("#78D4A5", "80–<90%", "Mayoritas sesuai"),
        ("#D9F4D9", ">50–<80%", "Mayoritas cukup sesuai"),
        ("#E6EAF0", "50%", "Mayoritas seimbang"),
        ("#F9C8D0", "40–<50%", "Mayoritas kurang sesuai"),
        ("#E43C49", "<40%", "Mayoritas tidak sesuai"),
        ("#F0F3F8", "—", "Tanpa data valid"),
    ]
    legend_html = "".join(
        f'<span class="lg"><i style="background:{color}"></i>'
        f'<b>{escape(range_)}</b> {escape(label)}</span>'
        for color, range_, label in legend
    )
    # Jika hanya satu minggu, jangan paksakan lebar 1000px.
    min_width = max(640, 160 + len(periods) * 96)
    return f"""<!doctype html><html lang="id"><head><meta charset="utf-8"/>
<style>
*{{box-sizing:border-box}}html,body{{margin:0;padding:0;background:transparent;
 font-family:Inter,'Segoe UI',Arial,sans-serif;color:#0B2855;font-size:11px}}
.scroller{{width:100%;max-height:{416 if len(summary) > 15 else 10000}px;overflow:auto;border:1px solid #BFD7F1;
 border-radius:8px;scrollbar-width:thin}}
table{{border-collapse:separate;border-spacing:0;min-width:{min_width}px;width:100%;
 table-layout:fixed;font-variant-numeric:tabular-nums}}
th,td{{height:26px;padding:4px 8px;text-align:center;border-right:1px solid #D6E3F1;
 border-bottom:1px solid #D6E3F1;white-space:nowrap}}
thead th{{position:sticky;top:0;z-index:3;background:linear-gradient(#155B9D,#0C3971);
 color:#fff;font-weight:800}}
th.admin{{position:sticky;left:0;z-index:2;min-width:145px;width:145px;
 background:#F3F8FF;text-align:left;font-weight:800;overflow:hidden;text-overflow:ellipsis}}
thead th:first-child{{position:sticky;left:0;z-index:4;min-width:145px;width:145px}}
th.wk{{min-width:96px}}td.cell{{font-weight:800;cursor:help}}
tr:hover th.admin{{background:#DDEDFC}}
.legend-title{{font-weight:850;margin:11px 0 6px;color:#15345F}}
.legend{{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;line-height:1.3}}
.lg{{display:inline-flex;align-items:center;gap:4px;font-size:10px;color:#34506E}}
.lg i{{display:inline-block;width:13px;height:13px;flex:0 0 13px;
 border:1px solid #C4D4E4;border-radius:3px}}
.lg b{{color:#15345F;font-weight:800}}
.note{{font-size:10px;color:#60768E;margin-top:6px}}
</style></head><body>
<div class="scroller"><table aria-label="Weekly Admin Performance Heatmap">
<thead><tr><th>Admin</th>{ths}</tr></thead>
<tbody>{''.join(lines)}</tbody></table></div>
<div class="legend-title">Catatan Warna (Heatmap)</div>
<div class="legend">{legend_html}</div>
<div class="note">Arahkan kursor ke sel untuk melihat jumlah offer.</div>
</body></html>"""


# -----------------------------------------------------------------------------
# 5. ADMIN PERFORMANCE DETAIL: satu tabel, navy, search/filter/sort/scrolling
# -----------------------------------------------------------------------------
def _status(ok: int, late: int, valid: int) -> str:
    if valid == 0:
        return "Data Tidak Tersedia"
    if ok > late:
        return "Mayoritas Sesuai NES"
    if late > ok:
        return "Mayoritas Melebihi NES"
    return "Seimbang"


def _detail(summary: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for i, (_, row) in enumerate(summary.iterrows(), start=1):
        rows.append({
            "No": i,
            "Admin": str(row["_admin"]),
            "Total Offer": int(row["offers"]),
            "≤3 Jam": int(row["ok"]),
            ">3 Jam": int(row["late"]),
            "Avg Entry Time (jam)": float(row["avg"]) if pd.notna(row["avg"]) else np.nan,
            "NES Compliance": float(row["compliance"]) if pd.notna(row["compliance"]) else np.nan,
            "Mayoritas Kepatuhan NES": _status(int(row["ok"]), int(row["late"]), int(row["valid"])),
        })
    return pd.DataFrame(rows, columns=[
        "No", "Admin", "Total Offer", "≤3 Jam", ">3 Jam",
        "Avg Entry Time (jam)", "NES Compliance", "Mayoritas Kepatuhan NES",
    ])


def _safe_json(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")


def _interactive_table(table: pd.DataFrame) -> str:
    cols = list(table.columns)
    numeric = {"No", "Total Offer", "≤3 Jam", ">3 Jam", "Avg Entry Time (jam)", "NES Compliance"}
    rows = []
    for values in table.itertuples(index=False, name=None):
        result = []
        for name, value in zip(cols, values):
            if pd.isna(value):
                result.append(None)
            elif name in numeric:
                number = float(value)
                result.append(number if math.isfinite(number) else None)
            else:
                result.append(str(value))
        rows.append(result)
    specs = [{"name": col, "numeric": col in numeric} for col in cols]
    template = r'''<!doctype html><html lang="id"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<style>
*{box-sizing:border-box}html,body{margin:0;padding:0;background:transparent;
 color:#10284d;font-family:Inter,'Segoe UI',Arial,sans-serif;font-size:12px}
.toolbar{display:flex;align-items:center;flex-wrap:wrap;gap:7px;margin-bottom:9px}
.toolbar input,.toolbar select{height:32px;min-width:0;border:1px solid #C7D9EB;
 border-radius:7px;background:#fff;color:#17345D;padding:0 9px;outline:none;font-size:11px}
.toolbar input:focus,.toolbar select:focus{border-color:#0E64AD;box-shadow:0 0 0 2px #DCECFB}
.toolbar .search{flex:1 1 165px;min-width:150px}
.toolbar select{flex:0 1 175px;max-width:205px}
.toolbar button,.pager button{border:1px solid #C7D9EB;border-radius:7px;
 background:#F3F8FD;color:#0B4279;cursor:pointer;font-weight:750}
.toolbar button{height:32px;padding:0 12px;font-size:11px}
.toolbar button:hover,.pager button:not(:disabled):hover{background:#DDECFB}
.table-wrap{width:100%;overflow:auto;border:1px solid #C7D9EB;
 border-radius:8px;scrollbar-width:thin;max-height:484px}
table{width:100%;min-width:910px;border-collapse:separate;border-spacing:0;table-layout:auto}
thead th{position:sticky;top:0;z-index:2;background:linear-gradient(180deg,#145B9D,#0B315E);
 color:#fff;font-size:11px;font-weight:800;text-align:center;padding:7px 7px;
 white-space:nowrap;cursor:pointer;user-select:none;border-right:1px solid #608DB9}
thead th:last-child{border-right:0}thead th:hover{background:#1769AC}
thead th:focus-visible{outline:2px solid #FFB944;outline-offset:-3px}
.arrow{font-size:9px;margin-left:4px;color:#C8E6FF}
tbody td{height:30px;padding:4px 7px;text-align:center;line-height:1.2;white-space:nowrap;
 border-right:1px solid #D7E4F2;border-bottom:1px solid #D7E4F2;
 color:#15365E;font-size:11px;font-weight:600}
tbody td:last-child{border-right:0}
tbody tr:nth-child(even){background:#EDF5FE}tbody tr:nth-child(odd){background:#FFF}
tbody tr:hover{background:#DDEDFC}tbody tr:last-child td{border-bottom:0}
td.num{font-variant-numeric:tabular-nums;text-align:right;color:#123A68;font-weight:700}
td.seq{text-align:center;color:#58718E}td.left{text-align:left;font-weight:750}
td.okcount{color:#087846;font-weight:850}td.latecount{color:#D62D40;font-weight:850}
.badge{display:inline-block;padding:3px 8px;border-radius:99px;font-size:10px;
 font-weight:800;line-height:1.15;white-space:nowrap}
.badge.ok{background:#DCF7E7;color:#08723C}
.badge.bad{background:#FFE0E6;color:#B92840}
.badge.na{background:#EDF2F8;color:#61778F}
.empty{text-align:center!important;color:#647C96;padding:20px!important}
.footer{display:flex;justify-content:space-between;align-items:center;
 gap:8px;flex-wrap:wrap;margin-top:9px;color:#58718E;font-size:11px}
.pager{display:flex;align-items:center;gap:7px}
.pager button{height:29px;padding:0 9px;font-size:11px}
.pager button:disabled{opacity:.4;cursor:default}
@media(max-width:720px){.toolbar .search{flex-basis:100%}
 .toolbar select{flex:1 1 130px;max-width:none}}
</style></head><body>
<div class="toolbar">
 <input id="search" class="search" type="search" placeholder="Cari admin atau data..." aria-label="Cari data admin"/>
 <select id="admin" aria-label="Filter Admin"><option value="">Semua Admin</option></select>
 <select id="status" aria-label="Filter Status"><option value="">Semua Status</option></select>
 <button id="reset" type="button">Reset</button>
</div>
<div class="table-wrap"><table aria-label="Admin Performance Detail">
 <thead><tr id="head"></tr></thead><tbody id="body"></tbody>
</table></div>
<div class="footer"><span id="summary"></span></div>
<script>
'use strict';
const COLS=__COLS__;
const ROWS=__ROWS__;

const byId=id=>document.getElementById(id);
const colIndex=name=>COLS.findIndex(c=>c.name===name);
const adminCol=colIndex('Admin'),statusCol=colIndex('Mayoritas Kepatuhan NES');
const okCol=colIndex('≤3 Jam'),lateCol=colIndex('>3 Jam');
const rateCol=colIndex('NES Compliance'),noCol=colIndex('No');
const fmtInt=new Intl.NumberFormat('id-ID',{maximumFractionDigits:0});
const fmtDec=new Intl.NumberFormat('id-ID',{minimumFractionDigits:2,maximumFractionDigits:2});
const fmtPct=new Intl.NumberFormat('id-ID',{minimumFractionDigits:1,maximumFractionDigits:1});
const lower=v=>String(v??'').toLocaleLowerCase('id-ID');
const collator=new Intl.Collator('id',{numeric:true,sensitivity:'base'});
let sortCol=-1,sortDesc=false;
function display(value,i){
 if(value===null||value===undefined||value==='')return '—';
 if(i===rateCol)return fmtPct.format(Number(value))+'%';
 if(i===colIndex('Avg Entry Time (jam)'))return fmtDec.format(Number(value));
 if(COLS[i].numeric)return fmtInt.format(Number(value));
 return String(value);
}
function addOptions(id,col){
 const vals=[...new Set(ROWS.map(r=>r[col]).filter(v=>v!==null&&String(v)!==''))];
 vals.sort((a,b)=>collator.compare(String(a),String(b)));
 for(const v of vals){const o=document.createElement('option');
 o.value=String(v);o.textContent=String(v);byId(id).appendChild(o);}
}
addOptions('admin',adminCol);addOptions('status',statusCol);
const head=byId('head');
COLS.forEach((column,i)=>{
 const th=document.createElement('th');th.tabIndex=0;th.setAttribute('role','button');
 th.setAttribute('aria-label','Urutkan '+column.name);
 const label=document.createElement('span');label.textContent=column.name;th.appendChild(label);
 const arrow=document.createElement('span');arrow.className='arrow';arrow.id='arrow'+i;
 th.appendChild(arrow);
 const change=()=>{if(sortCol===i)sortDesc=!sortDesc;
 else{sortCol=i;sortDesc=column.numeric;}render();};
 th.addEventListener('click',change);
 th.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();change();}});
 head.appendChild(th);
});
function selected(){
 const q=lower(byId('search').value.trim());
 const admin=byId('admin').value,status=byId('status').value;
 const found=ROWS.map((values,index)=>({values,index})).filter(r=>
  (!admin||r.values[adminCol]===admin)&&(!status||r.values[statusCol]===status)&&
  (!q||r.values.some((v,i)=>lower(v).includes(q)||lower(display(v,i)).includes(q))));
 if(sortCol>=0)found.sort((a,b)=>{
  const x=a.values[sortCol],y=b.values[sortCol];
  if(x===null&&y===null)return a.index-b.index;
  if(x===null)return 1;if(y===null)return -1;
  const diff=COLS[sortCol].numeric?Number(x)-Number(y):collator.compare(String(x),String(y));
  return (sortDesc?-diff:diff)||(a.index-b.index);
 });
 return found;
}
function badgeClass(value){
 if(value==='Mayoritas Sesuai NES')return 'ok';
 if(value==='Mayoritas Melebihi NES')return 'bad';
 return 'na';
}
function render(){
 const rows=selected(); const start=0, from=0, chunk=rows;
 const tbody=byId('body');tbody.replaceChildren();const fragment=document.createDocumentFragment();
 if(!chunk.length){const tr=document.createElement('tr'),td=document.createElement('td');
 td.colSpan=COLS.length;td.className='empty';td.textContent='Tidak ada data yang sesuai filter.';
 tr.appendChild(td);fragment.appendChild(tr);}
 for(const item of chunk){const tr=document.createElement('tr');
 item.values.forEach((value,i)=>{
  const td=document.createElement('td');
  if(i===noCol)td.classList.add('seq');
  else if(COLS[i].numeric)td.classList.add('num');
  if(i===adminCol)td.classList.add('left');
  if(i===okCol)td.classList.add('okcount');
  if(i===lateCol)td.classList.add('latecount');
  if(i===statusCol||i===rateCol){
   const badge=document.createElement('span');badge.className='badge ';
   if(i===statusCol){badge.className+=badgeClass(String(value));badge.textContent=String(value??'—');}
   else{badge.className+=value===null?'na':Number(value)>50?'ok':Number(value)<50?'bad':'na';
    badge.textContent=display(value,i);}
   td.appendChild(badge);
  }else{td.textContent=display(value,i);}
  td.title=display(value,i);tr.appendChild(td);
 });fragment.appendChild(tr);}
 tbody.appendChild(fragment);
 document.querySelector('.table-wrap').style.maxHeight=rows.length>15?'484px':'none';
 byId('summary').textContent=rows.length?
  `Menampilkan ${start+1}–${start+chunk.length} dari ${fmtInt.format(rows.length)} admin`:
  '0 admin ditemukan';
 COLS.forEach((_,i)=>{byId('arrow'+i).textContent=i===sortCol?(sortDesc?' ▼':' ▲'):' ⇅';});
}
byId('search').addEventListener('input',()=>{render();});
for(const id of ['admin','status'])byId(id).addEventListener('change',()=>{render();});
byId('reset').addEventListener('click',()=>{
 byId('search').value='';byId('admin').value='';byId('status').value='';
 sortCol=-1;sortDesc=false;render();
});
render();
</script></body></html>'''
    return template.replace("__COLS__", _safe_json(specs)).replace("__ROWS__", _safe_json(rows))


# -----------------------------------------------------------------------------
# 6. INSIGHTS — data nyata, bukan angka desain
# -----------------------------------------------------------------------------
def _insights(summary: pd.DataFrame, stats: dict) -> str:
    if summary.empty:
        return ""
    top = summary.iloc[0]
    small = summary.sort_values(["offers", "_admin"], ascending=[True, True]).iloc[0]
    share = 100 * int(top["offers"]) / stats["offers"] if stats["offers"] else 0
    workload = (f"Beban kerja tertinggi ditangani {top['_admin']} "
                f"({_int(top['offers'])} offer; {_pct(share)} dari total). "
                f"Terendah: {small['_admin']} ({_int(small['offers'])} offer).")
    if stats["valid"]:
        average = _dec(stats["avg_hours"])
        relation = "di bawah atau sama dengan" if stats["avg_hours"] <= TARGET else "di atas"
        performance = (f"Rata-rata Entry Time seluruh admin {average} jam, {relation} "
                       f"batas NES {_dec(TARGET, 0)} jam. "
                       f"Compliance keseluruhan {_pct(stats['compliance'])} "
                       f"({_int(stats['ok'])} dari {_int(stats['valid'])} offer valid).")
    else:
        performance = "Belum ada Entry Time valid untuk menghitung kinerja NES."
    with_valid = summary.loc[summary["valid"] > 0]
    if with_valid.empty:
        priority = "Tidak ada Entry Time valid untuk menentukan prioritas evaluasi."
    elif int(with_valid["late"].sum()) == 0:
        priority = "Seluruh offer dengan Entry Time valid pada filter ini memenuhi NES ≤3 jam."
    else:
        worst = with_valid.sort_values(["compliance", "late", "_admin"],
                                       ascending=[True, False, True]).iloc[0]
        priority = (f"{worst['_admin']} memiliki compliance terendah "
                    f"({_pct(worst['compliance'])}; {_int(worst['late'])} offer >3 jam "
                    f"dari {_int(worst['valid'])} offer valid). "
                    "Perlu evaluasi proses; kompleksitas penawaran belum dikendalikan.")
    items = [
        ("blue", "people", "Workload Insight", workload),
        ("gold", "bars", "Performance Insight", performance),
        ("pink", "warning", "Priority Attention", priority),
    ]
    cards = "".join(
        f'<div class="nes-ad-insight {tone}">{_svg(icon)}<div>'
        f'<strong>{escape(title)}</strong><span>{escape(message)}</span></div></div>'
        for tone, icon, title, message in items
    )
    return f'<div class="nes-ad-insights">{cards}</div>'


# -----------------------------------------------------------------------------
# 7. RENDER — dipanggil oleh app.py, filter/header global tidak digandakan
# -----------------------------------------------------------------------------
def render() -> None:
    st.markdown(PAGE_CSS, unsafe_allow_html=True)
    bundle = st.session_state.get("nes_bundle")
    if bundle is None:
        st.error("Data NES belum dimuat. Jalankan dashboard melalui app.py.")
        return

    all_offers = bundle.offers
    filters = st.session_state.get("nes_filters") or {
        "months": None, "weeks": None, "groups": None,
    }
    offers = filter_offers(all_offers, filters)
    if offers.empty:
        empty_state()
        return
    invalid = int((~offers["entry_valid"]).sum())
    if invalid: st.warning(f"{invalid} offer tanpa Entry Time valid; tidak masuk indikator durasi.")
    try:
        frame, no_admin = _prepare(offers)
    except ValueError as error:
        st.error(str(error))
        return
    if frame.empty:
        st.info("Belum ada offer dengan nama Admin yang terisi untuk filter ini.")
        return

    st.caption("Interpretasikan volume, durasi, dan kepatuhan bersama; kompleksitas penawaran belum diperhitungkan.")
    summary = _admin_summary(frame)
    weekly = _weekly_summary(frame)
    periods = _periods(frame)
    stats = _stats(frame, summary)
    old = _previous_stats(all_offers, filters)

    # 4 KPI — dibandingkan dengan periode sebelumnya hanya bila data tersedia.
    kpis = [
        ("people", "Total Active Admin", _int(stats["admins"]),
         "Jumlah admin yang menangani offer",
         _delta(stats["admins"], old["admins"] if old else None, kind="count")),
        ("layers", "Total Offers Handled", _int(stats["offers"]),
         "Offer yang ditangani admin teridentifikasi",
         _delta(stats["offers"], old["offers"] if old else None, kind="relative")),
        ("bars", "Avg Offers per Admin", _dec(stats["per_admin"], 1),
         "Rata-rata volume kerja per admin",
         _delta(stats["per_admin"], old["per_admin"] if old else None,
                kind="relative", higher_better=None)),
        ("shield", "NES Compliance Rate", _pct(stats["compliance"]),
         f'{_int(stats["ok"])} dari {_int(stats["valid"])} offer valid ≤{_dec(TARGET, 0)} jam',
         _delta(stats["compliance"], old["compliance"] if old else None,
                kind="pp", higher_better=True)),
    ]
    for col, values in zip(st.columns(4, gap="small"), kpis):
        with col:
            st.markdown(_kpi(*values), unsafe_allow_html=True)

    st.markdown('<div style="height:8px"></div>', unsafe_allow_html=True)
    left, right = st.columns(2, gap="medium", vertical_alignment="top")
    with left:
        with st.container(key="nes_ad_volume_card"):
            st.markdown(_heading("bars", "Offer Volume by Admin",
                        "Jumlah offer yang ditangani setiap admin"),
                        unsafe_allow_html=True)
            with st.container(height="content" if len(summary) <= 15 else 427, border=False):
                st.plotly_chart(_volume_figure(summary), width="stretch",
                                key="nes_ad_volume_plot",
                                config={"displaylogo": False, "displayModeBar": False})
    with right:
        with st.container(key="nes_ad_entry_card"):
            st.markdown(_heading("clock", "Average Entry Time by Admin",
                        "Rata-rata Entry Time per admin dan target NES"),
                        unsafe_allow_html=True)
            with st.container(height="content" if len(summary) <= 15 else 427, border=False):
                st.plotly_chart(_entry_figure(summary), use_container_width=True)

    st.markdown('<div style="height:8px"></div>', unsafe_allow_html=True)
    left, right = st.columns(2, gap="medium", vertical_alignment="top")
    with left:
        with st.container(key="nes_ad_compliance_card"):
            st.markdown(_heading("shield", "NES Compliance by Admin",
                        "Proporsi offer ≤3 jam dan >3 jam per admin"),
                        unsafe_allow_html=True)
            with st.container(height="content" if len(summary) <= 15 else 427, border=False):
                st.plotly_chart(_compliance_figure(summary), width="stretch",
                                key="nes_ad_compliance_plot",
                                config={"displaylogo": False, "displayModeBar": False})
    with right:
        with st.container(key="nes_ad_heatmap_card"):
            st.markdown(_heading("calendar", "Weekly Admin Performance",
                        "NES Compliance Rate per admin dan minggu"),
                        unsafe_allow_html=True)
            components.html(_heatmap_html(summary, weekly, periods),
                            height=(26 * (len(summary) + 1) + 2 if len(summary) <= 15 else 416) + 135, scrolling=False)

    st.markdown('<div style="height:8px"></div>', unsafe_allow_html=True)
    left, right = st.columns([1.38, 1.0], gap="medium", vertical_alignment="top")
    with left:
        with st.container(key="nes_ad_detail_card"):
            st.markdown(_heading("table", "Admin Performance Detail",
                        "Klik judul kolom untuk sort; cari dan filter data"),
                        unsafe_allow_html=True)
            detail = _detail(summary)
            components.html(_interactive_table(detail), height=(30 * max(1, len(detail)) + 32 if len(detail) <= 15 else 484) + 125, scrolling=False)
            st.download_button(
                "⬇ Unduh seluruh Admin Performance Detail (CSV)",
                data=detail.to_csv(index=False).encode("utf-8-sig"),
                file_name="NES_Admin_Performance_Detail.csv", mime="text/csv",
                key="nes_ad_download", width="stretch",
            )
    with right:
        with st.container(key="nes_ad_insights_card"):
            st.markdown(_heading("bulb", "Admin Insights",
                        "Temuan utama terkait beban kerja dan kinerja admin"),
                        unsafe_allow_html=True)
            st.markdown(_insights(summary, stats), unsafe_allow_html=True)

    # Catatan audit ringkas, bukan panel definisi indikator.
    notes = []
    if no_admin:
        notes.append(f"{_int(no_admin)} offer tanpa nama admin tidak dimasukkan ke analisis per admin")
    invalid = stats["offers"] - stats["valid"]
    if invalid:
        notes.append(f"{_int(invalid)} offer dengan Entry Time tidak valid tidak dihitung sebagai sesuai/terlambat")
    if notes:
        st.markdown('<div class="nes-ad-note">Catatan data: '
                    + escape("; ".join(notes)) + '.</div>', unsafe_allow_html=True)
