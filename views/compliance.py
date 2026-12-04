"""NES Dashboard — Page 4 / NES Compliance Analysis.

PASANG:
    Salin file ini menjadi views/compliance.py dalam proyek Streamlit NES.
    app.py sudah memanggil st.Page(compliance.render), jadi tidak perlu
    membuat navigasi, header, atau filter baru di halaman ini.

SUMBER DATA:
    st.session_state['nes_bundle'].offers — hasil pipeline Excel yang sama
    dengan Page 1–3. Filter: st.session_state['nes_filters'].

KLASIFIKASI RESMI KANTOR (berdasarkan Total Entry Time):
    <= 1 jam      : Compliant
    > 1 s.d. 3 jam: Compliant
    > 3 jam       : Non-Compliant

ANALISIS INTERNAL (HANYA untuk offer >3 jam):
    Moderate: >3 s.d. 4 jam
    High    : >4 s.d. 6 jam
    Critical: >6 jam

PALET GRAFIK RESMI (dipilih pengguna):
    <=1 jam   Blue #245A96
    >1–3 jam  Amber     #E9AA38
    >3 jam    Red       #D5545A

LAYOUT: 4 KPI, 2 grafik resmi, 3 grafik severity, tabel + insights.

Catatan: batas severity merupakan rancangan analitis internal,
BUKAN standar resmi perusahaan. Semua angka dihitung dari data aktual,
bukan angka ilustrasi dalam JPG mockup.
"""

from __future__ import annotations

from html import escape
import json
import math
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from nes.metrics import filter_offers, month_name, previous_period_comparison
from nes.settings import GROUP_ORDER, NES_TARGET_HOURS
from nes.ui import empty_state


# -----------------------------------------------------------------------------
# 1. KLASIFIKASI DAN WARNA
# -----------------------------------------------------------------------------

# Aturan perusahaan: maksimum 3 jam. Gunakan setting proyek supaya konsisten.
TARGET = float(NES_TARGET_HOURS)
OFFICIAL = ("≤1 jam", ">1–3 jam", ">3 jam")
SEVERITY = ("Moderate", "High", "Critical")
OFFICIAL_COLORS = {"≤1 jam": "#245A96", ">1–3 jam": "#E9AA38", ">3 jam": "#D5545A"}
SEVERITY_COLORS = {"Moderate": "#F5B83D", "High": "#EF8552", "Critical": "#E44755"}
NAVY = "#104E90"
INK = "#10254F"

PAGE_CSS = r"""
<style>
/* Page 4: cards grow with content. NO fixed heights or clipped chart areas. */
.nes-cmp-kpi, .nes-cmp-insights-card, .nes-cmp-heading {
  font-family:Inter,'Segoe UI',Arial,sans-serif;
}
.nes-cmp-kpi {
  min-height:110px;box-sizing:border-box;background:#FFF;border:1px solid #BFD7F1;
  border-radius:13px;box-shadow:0 2px 5px #173F691B;
  padding:12px;display:flex;align-items:center;gap:10px;min-width:0;
}
.nes-cmp-kpi-icon {
  width:49px;height:49px;flex:0 0 49px;border-radius:50%;
  background:#E3F2FF;color:#0758A4;display:flex;align-items:center;justify-content:center;
}
.nes-cmp-kpi-icon svg {width:29px;height:29px;fill:none;stroke:currentColor;
  stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round;}
.nes-cmp-kpi-body {min-width:0;flex:1;}
.nes-cmp-kpi-label {font-size:13px;font-weight:800;color:#0B2058;line-height:1.14;}
.nes-cmp-kpi-value {font-size:29px;font-weight:850;color:#081C52;
  line-height:1.1;margin-top:3px;white-space:nowrap;letter-spacing:-.5px;}
.nes-cmp-kpi-sub {font-size:10px;font-weight:600;color:#31506F;
  line-height:1.25;margin-top:4px;overflow-wrap:anywhere;}
.nes-cmp-delta {flex:0 0 73px;max-width:73px;min-height:56px;
  border-radius:9px;background:#EAF2FA;color:#426689;text-align:center;
  padding:7px 5px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;}
.nes-cmp-delta.good {background:#E6F8ED;color:#078143;}
.nes-cmp-delta.bad {background:#FFE8EB;color:#C83143;}
.nes-cmp-delta strong {font-size:12px;font-weight:850;white-space:nowrap;}
.nes-cmp-delta small {font-size:9px;line-height:1.2;margin-top:3px;
  color:#3B5876;font-weight:700;}
.nes-cmp-heading {display:flex;gap:9px;align-items:flex-start;min-width:0;color:#071D55;}
.nes-cmp-heading svg {width:24px;height:24px;flex:0 0 24px;stroke:#0757A5;
  fill:none;stroke-width:2.3;stroke-linecap:round;stroke-linejoin:round;}
.nes-cmp-heading strong {display:block;font-size:15px;font-weight:850;
  line-height:1.16;letter-spacing:-.15px;}
.nes-cmp-heading small {display:block;font-size:10.5px;color:#375272;
  font-weight:600;line-height:1.25;margin-top:3px;}
.st-key-nes_cmp_official_card,
.st-key-nes_cmp_severity_card,
.st-key-nes_cmp_weekly_card,
.st-key-nes_cmp_groups_card,
.st-key-nes_cmp_rank_card,
.st-key-nes_cmp_table_card {
  box-sizing:border-box!important;background:#FFF!important;
  border:1px solid #BFD7F1!important;border-radius:13px!important;
  box-shadow:0 2px 5px #173F691B!important;
  padding:13px 15px!important;min-width:0!important;
  height:auto!important;overflow:visible!important;
}
.st-key-nes_cmp_official_card {min-height:345px!important;}
.st-key-nes_cmp_severity_card {min-height:380px!important;}
.st-key-nes_cmp_weekly_card {min-height:345px!important;}
.st-key-nes_cmp_groups_card,.st-key-nes_cmp_rank_card {min-height:380px!important;}
.st-key-nes_cmp_table_card {min-height:0!important;}
/* The inherited global gap remains intact; never collapse descendants to 0px. */
.st-key-nes_cmp_official_card [data-testid='stVerticalBlock'],
.st-key-nes_cmp_severity_card [data-testid='stVerticalBlock'],
.st-key-nes_cmp_weekly_card [data-testid='stVerticalBlock'],
.st-key-nes_cmp_groups_card [data-testid='stVerticalBlock'],
.st-key-nes_cmp_rank_card [data-testid='stVerticalBlock'],
.st-key-nes_cmp_table_card [data-testid='stVerticalBlock'] {gap:.45rem!important;}
.st-key-nes_cmp_official_card [data-testid='stPlotlyChart'],
.st-key-nes_cmp_severity_card [data-testid='stPlotlyChart'],
.st-key-nes_cmp_weekly_card [data-testid='stPlotlyChart'],
.st-key-nes_cmp_groups_card [data-testid='stPlotlyChart'],
.st-key-nes_cmp_rank_card [data-testid='stPlotlyChart'] {margin:0!important;padding:0!important;}
.st-key-nes_cmp_rank_card [data-testid='stSelectbox'] {margin:0!important;}
.st-key-nes_cmp_rank_card [data-testid='stSelectbox'] [data-baseweb='select']>div {
  min-height:34px!important;height:34px!important;font-size:12px!important;
  border-color:#C9DAED!important;}
.st-key-nes_cmp_table_card iframe {border:0!important;}
.st-key-nes_cmp_table_card [data-testid='stDownloadButton'] button {
  min-height:34px!important;height:34px!important;border:1px solid #BFD7F1!important;
  border-radius:8px!important;background:#F1F7FF!important;color:#0B3971!important;
  font-size:12px!important;font-weight:750!important;}
.nes-cmp-insights-card {min-height:0;box-sizing:border-box;
  border:1px solid #BFD7F1;border-radius:13px;background:#FFF;
  box-shadow:0 2px 5px #173F691B;padding:13px 15px;
  font-family:Inter,'Segoe UI',Arial,sans-serif;}
.nes-cmp-insights-list {display:grid;gap:11px;margin-top:15px;}
.nes-cmp-insight {min-height:102px;box-sizing:border-box;border-radius:10px;
  display:flex;align-items:center;gap:12px;padding:14px;}
.nes-cmp-insight.blue {background:#D9EAFF;}
.nes-cmp-insight.gold {background:#FFF0C8;}
.nes-cmp-insight.pink {background:#FFE3EB;}
.nes-cmp-insight svg {width:29px;height:29px;flex:0 0 29px;
  fill:none;stroke:#0C326C;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round;}
.nes-cmp-insight.pink svg {stroke:#DF3041;}
.nes-cmp-insight strong {display:block;font-size:13px;font-weight:850;
  line-height:1.18;color:#0B2252;}
.nes-cmp-insight span {display:block;font-size:11px;font-weight:600;
  color:#172E54;line-height:1.35;margin-top:4px;}
/* Standalone legend: Plotly donut gets its own full drawing area. */
.nes-cmp-donut-legend {
  display:flex;flex-direction:column;gap:15px;justify-content:center;
  padding:6px 0 6px 4px;font-family:Inter,'Segoe UI',Arial,sans-serif;
}
.nes-cmp-donut-legend-row {display:grid;grid-template-columns:12px minmax(0,1fr);
  align-items:center;column-gap:10px;row-gap:2px;min-width:0;}
.nes-cmp-donut-swatch {width:11px;height:11px;border-radius:2px;grid-row:span 2;}
.nes-cmp-donut-label {color:#10254F;font-size:13px;font-weight:750;
  line-height:1.15;white-space:normal;overflow-wrap:anywhere;}
.nes-cmp-donut-pct {color:#405D7A;font-size:11px;font-weight:650;line-height:1.2;}
.nes-cmp-donut-note {font-size:10px;color:#627C97;line-height:1.3;margin-top:3px;}
@media(max-width:1400px) {
  .nes-cmp-donut-legend {gap:11px;}
  .nes-cmp-donut-label {font-size:11.5px;}
  .nes-cmp-donut-pct {font-size:10px;}

  .nes-cmp-kpi {padding:9px;gap:7px;}
  .nes-cmp-kpi-icon {width:43px;height:43px;flex-basis:43px;}
  .nes-cmp-kpi-icon svg {width:26px;height:26px;}
  .nes-cmp-kpi-label {font-size:12px;}
  .nes-cmp-kpi-value {font-size:26px;}
  .nes-cmp-kpi-sub {font-size:9px;}
  .nes-cmp-delta {flex-basis:65px;max-width:65px;}
  .nes-cmp-delta strong {font-size:11px;}
  .nes-cmp-heading strong {font-size:13.5px;}
  .nes-cmp-heading small {font-size:10px;}
}
@media(max-width:700px) {
  .nes-cmp-insights-card {min-height:0;}
  .nes-cmp-insight {min-height:80px;}
}
</style>
"""

ICONS = {
    "shield": '<path d="M12 2 21 6v6c0 5-3.5 8.3-9 10-5.5-1.7-9-5-9-10V6z"/><path d="m8 12 3 3 5-6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/>',
    "timer": '<circle cx="12" cy="13" r="8"/><path d="M9 2h6M12 5V3M12 9v5l3 2"/>',
    "warning": '<path d="M12 3 22 21H2L12 3Z"/><path d="M12 9v5M12 18h.01"/>',
    "pie": '<path d="M12 2v10h10"/><path d="M10 2a10 10 0 1 0 12 12H10z"/>',
    "trend": '<path d="M3 17 9 11l4 4 8-9M15 6h6v6"/>',
    "layers": '<path d="m12 2 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 17l9 5 9-5"/>',
    "bars": '<path d="M4 20v-6h3v6M11 20V9h3v11M18 20V4h3v16"/>',
    "table": '<rect x="2" y="3" width="20" height="18" rx="2"/><path d="M2 9h20M8 9v12M2 15h20"/>',
    "bulb": '<path d="M9 18h6M10 22h4M9 14a7 7 0 1 1 6 0c-1.2 1-1.5 2-1.5 4h-3c0-2-.3-3-1.5-4Z"/>',
}


def _svg(name: str) -> str:
    return ('<svg viewBox="0 0 24 24" aria-hidden="true">'
            + ICONS[name] + '</svg>')


def _heading(icon: str, title: str, subtitle: str) -> str:
    return ('<div class="nes-cmp-heading">' + _svg(icon)
            + '<div><strong>' + escape(title) + '</strong>'
            + '<small>' + escape(subtitle) + '</small></div></div>')


def _count(value: object) -> str:
    return f"{int(value):,}".replace(",", ".")


def _decimal(value: object, digits: int = 2) -> str:
    if pd.isna(value):
        return "—"
    return f"{float(value):.{digits}f}".replace(".", ",")


def _percent(value: object, digits: int = 1) -> str:
    return "—" if pd.isna(value) else _decimal(value, digits) + "%"


def _nice(value: object) -> str:
    if pd.isna(value) or not str(value).strip():
        return "Tidak Tersedia"
    return str(value).strip()


# -----------------------------------------------------------------------------
# 2. DATA: 1 BARIS = 1 OFFER; MISSING TIDAK DIANGGAP TERLAMBAT
# -----------------------------------------------------------------------------

def _prepare(offers: pd.DataFrame) -> pd.DataFrame:
    """Buat kategori yang saling eksklusif, memakai Entry Time asli (tak dibulatkan).

    Menggunakan entry_valid dari pipeline bersama. Negative/non-finite values
    tetap tidak valid, meskipun ada penanda valid yang keliru.
    """
    required = {"entry_time_hours", "entry_valid", "business_group", "cob",
                "class_name", "month", "operational_week"}
    missing = sorted(required - set(offers.columns))
    if missing:
        raise ValueError("Kolom data NES belum tersedia: " + ", ".join(missing))

    frame = offers.copy()
    hours = pd.to_numeric(frame["entry_time_hours"], errors="coerce")
    validity = frame["entry_valid"].fillna(False).astype(bool)
    frame["_hours"] = hours
    frame["_valid"] = validity & hours.notna() & np.isfinite(hours) & hours.ge(0)
    frame["_late"] = frame["_valid"] & hours.gt(TARGET)
    frame["_delay"] = (hours - TARGET).where(frame["_late"])

    frame["_official"] = "Tidak Valid"
    frame.loc[frame["_valid"] & hours.le(1), "_official"] = OFFICIAL[0]
    frame.loc[frame["_valid"] & hours.gt(1) & hours.le(TARGET), "_official"] = OFFICIAL[1]
    frame.loc[frame["_late"], "_official"] = OFFICIAL[2]

    frame["_severity"] = ""
    frame.loc[frame["_late"] & hours.le(4), "_severity"] = SEVERITY[0]
    frame.loc[frame["_late"] & hours.gt(4) & hours.le(6), "_severity"] = SEVERITY[1]
    frame.loc[frame["_late"] & hours.gt(6), "_severity"] = SEVERITY[2]

    for col in ("business_group", "cob", "class_name"):
        frame[col] = frame[col].map(_nice)
    return frame


def _metrics(frame: pd.DataFrame) -> dict:
    valid = frame.loc[frame["_valid"]]
    late = valid.loc[valid["_late"]]
    n_valid, n_late = len(valid), len(late)
    return {
        "offers": len(frame),
        "valid": n_valid,
        "compliant": n_valid - n_late,
        "rate": 100 * (n_valid - n_late) / n_valid if n_valid else np.nan,
        "late": n_late,
        "avg_delay": float(late["_delay"].mean()) if n_late else np.nan,
        "median_delay": float(late["_delay"].median()) if n_late else np.nan,
        "critical": int((late["_severity"] == "Critical").sum()),
    }


def _comparison(all_offers: pd.DataFrame, filters: dict) -> dict | None:
    """Periode pembanding memakai logika yang sama dengan Page 3.

    Jika periode sebelumnya tidak ada, delta ditampilkan '—', bukan angka fiktif.
    """
    try:
        comparison = previous_period_comparison(all_offers, filters)
        if not comparison or not comparison.get("months"):
            return None
        previous = filter_offers(all_offers, {**filters, "months": comparison["months"]})
        if previous.empty:
            return None
        old = _metrics(_prepare(previous))
        return old if old["valid"] > 0 else None
    except (ValueError, KeyError, TypeError):
        return None


def _delta(now: float, old: float | None, *, kind: str,
           higher_better: bool) -> tuple[str, str]:
    if old is None or pd.isna(now) or pd.isna(old):
        return "—", "neutral"
    diff = float(now) - float(old)
    if kind == "pp":
        text = f"{_decimal(abs(diff), 1)} p.p."
    elif kind == "hours":
        text = f"{_decimal(abs(diff), 2)} jam"
    elif float(old) == 0:
        text = f"{_count(abs(round(diff)))} offer"
    else:
        text = _percent(abs(diff) / float(old) * 100)
    arrow = "↑" if diff > 1e-10 else "↓" if diff < -1e-10 else "→"
    tone = ("neutral" if abs(diff) <= 1e-10 else
            "good" if (diff > 0) == higher_better else "bad")
    return f"{arrow} {text}", tone


def _kpi(icon: str, label: str, value: str, subtitle: str,
         delta: tuple[str, str]) -> str:
    delta_text, tone = delta
    caption = "vs. periode sebelumnya" if delta_text != "—" else "pembanding tidak tersedia"
    return (
        '<div class="nes-cmp-kpi">'
        + '<div class="nes-cmp-kpi-icon">' + _svg(icon) + '</div>'
        + '<div class="nes-cmp-kpi-body">'
        + f'<div class="nes-cmp-kpi-label">{escape(label)}</div>'
        + f'<div class="nes-cmp-kpi-value">{escape(value)}</div>'
        + f'<div class="nes-cmp-kpi-sub">{escape(subtitle)}</div></div>'
        + f'<div class="nes-cmp-delta {escape(tone)}"><strong>'
        + escape(delta_text) + '</strong><small>' + escape(caption)
        + '</small></div></div>'
    )


# -----------------------------------------------------------------------------
# 3. GRAFIK: KATEGORI RESMI, TREN MINGGUAN, SEVERITY INTERNAL
# -----------------------------------------------------------------------------

def _base_chart(fig: go.Figure, height: int, margin: dict | None = None) -> go.Figure:
    fig.update_layout(
        template="plotly_white", height=height,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, Arial", size=11, color=INK),
        margin=margin or dict(l=25, r=20, t=16, b=35),
        hoverlabel=dict(bgcolor="#123C72", font=dict(color="white", size=11)),
    )
    return fig


def _donut_figure(values: list[int], labels: tuple[str, ...],
                  colors: dict[str, str], center_title: str,
                  center_subtitle: str, *, severity: bool = False) -> go.Figure:
    """Donut Plotly interaktif, tanpa legend bawaan yang memperkecil pie.

    Persentase dicetak dengan font putih seragam pada irisan. Angka asli
    muncul saat hover. Legend ditampilkan di kolom HTML terpisah.
    """
    total = int(sum(values))
    height = 267 if severity else 267
    fig = _base_chart(go.Figure(), height, dict(l=2, r=2, t=6, b=6))
    if total == 0:
        fig.add_annotation(text="Tidak ada offer pada kategori ini",
                           x=.5, y=.5, xref="paper", yref="paper",
                           showarrow=False, font=dict(color="#647D97", size=12))
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        return fig

    percentages = [100.0 * int(v) / total for v in values]
    fig.add_trace(go.Pie(
        labels=list(labels),
        values=[int(v) for v in values],
        hole=.53,
        sort=False,
        direction="clockwise",
        rotation=0,
        marker=dict(colors=[colors[label] for label in labels],
                    line=dict(color="#FFFFFF", width=2)),
        text=[_percent(pct) if v else "" for v, pct in zip(values, percentages)],
        textinfo="text",
        textposition="inside",
        insidetextorientation="horizontal",
        textfont=dict(size=12, family="Arial, sans-serif", color="#FFFFFF"),
        hovertext=[f"Persentase: {_percent(pct)}<br>"
                   f"Jumlah offer: <b>{_count(v)}</b>"
                   for v, pct in zip(values, percentages)],
        hovertemplate="<b>%{label}</b><br>%{hovertext}<extra></extra>",
        domain=dict(x=[0, 1], y=[0, 1]),
        showlegend=False,
    ))
    fig.add_annotation(
        x=.5, y=.5, xref="paper", yref="paper", showarrow=False,
        align="center",
        text=(f"<b>{escape(center_title)}</b><br>"
              f"<span style='font-size:10px;color:#647D97'>"
              f"{escape(center_subtitle)}</span>"),
        font=dict(family="Arial, sans-serif", size=18, color=NAVY),
    )
    fig.update_layout(
        showlegend=False,
        uniformtext_minsize=10,
        uniformtext_mode="hide",
        hovermode="closest",
    )
    return fig


def _donut_legend(values: list[int], labels: tuple[str, ...],
                  colors: dict[str, str]) -> str:
    """Legend rapi, tidak mengambil area gambar Plotly; tanpa angka mentah."""
    total = sum(int(v) for v in values)
    rows = []
    for label, value in zip(labels, values):
        pct = 100.0 * int(value) / total if total else 0.0
        rows.append(
            '<div class="nes-cmp-donut-legend-row">'
            f'<span class="nes-cmp-donut-swatch" style="background:{colors[label]}"></span>'
            f'<span class="nes-cmp-donut-label">{escape(label)}</span>'
            f'<span class="nes-cmp-donut-pct">{escape(_percent(pct))} dari total</span>'
            '</div>'
        )
    return ('<div class="nes-cmp-donut-legend">'
            + ''.join(rows)
            + '<div class="nes-cmp-donut-note">Arahkan kursor ke irisan untuk melihat jumlah offer.</div>'
            + '</div>')


def _weekly(frame: pd.DataFrame) -> pd.DataFrame:
    valid = frame.loc[frame["_valid"]].copy()
    if valid.empty:
        return pd.DataFrame(columns=["month", "operational_week", *OFFICIAL, "total"])
    counts = valid.groupby(["month", "operational_week", "_official"],
                           dropna=False, observed=True).size().unstack(fill_value=0)
    for label in OFFICIAL:
        if label not in counts:
            counts[label] = 0
    result = counts.reset_index()
    result["_month_order"] = result["month"].astype(str)
    result["_week_order"] = pd.to_numeric(result["operational_week"], errors="coerce")
    result = result.sort_values(["_month_order", "_week_order"], kind="stable")
    result["total"] = result[list(OFFICIAL)].sum(axis=1)
    return result.drop(columns=["_month_order", "_week_order"])


def _week_label(month: object, week: object) -> str:
    try:
        month_label = month_name(str(month), short=True)
    except (ValueError, KeyError, TypeError):
        month_label = str(month)
    try:
        week_label = f"W{int(week)}"
    except (ValueError, TypeError):
        week_label = "W?"
    return f"{month_label} {week_label}"


def _weekly_figure(weekly: pd.DataFrame) -> go.Figure:
    """Keep absolute offer volume as bar height; label each segment with its
    within-week percentage. The tooltip gives the original offer count.
    """
    fig = go.Figure()
    if weekly.empty:
        fig.add_annotation(text="Tidak ada Entry Time valid untuk ditampilkan",
                           x=.5, y=.5, showarrow=False)
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        return _base_chart(fig, 268)

    weeks = [_week_label(m, w) for m, w in zip(
        weekly["month"], weekly["operational_week"])]
    totals = weekly["total"].astype(int).tolist()
    for label in OFFICIAL:
        counts = weekly[label].astype(int).tolist()
        percentages = [100.0 * count / total if total else 0.0
                       for count, total in zip(counts, totals)]
        fig.add_trace(go.Bar(
            x=weeks, y=counts, name=label,
            marker=dict(color=OFFICIAL_COLORS[label]),
            text=[_percent(pct) if count and pct >= 7.0 else ""
                  for count, pct in zip(counts, percentages)],
            textposition="inside", insidetextanchor="middle",
            textfont=dict(color="#FFFFFF", size=11,
                          family="Arial, sans-serif"),
            customdata=[[_count(count), _percent(pct), _count(total)]
                        for count, pct, total in zip(counts, percentages, totals)],
            hovertemplate=(f"<b>{escape(label)}</b><br>"
                           "Persentase: %{customdata[1]}<br>"
                           "Jumlah offer: <b>%{customdata[0]}</b><br>"
                           "Offer valid minggu: %{customdata[2]}"
                           "<extra></extra>"),
        ))
    fig.update_layout(
        barmode="stack", bargap=.27, showlegend=True,
        legend=dict(orientation="h", traceorder="normal", x=.0, y=1.19,
                    font=dict(size=10), bgcolor="rgba(0,0,0,0)"),
        xaxis=dict(type="category", categoryorder="array", categoryarray=weeks,
                   tickangle=-24 if len(weekly) > 8 else 0,
                   showgrid=False, linecolor="#B6C9DF", tickfont=dict(size=9)),
        yaxis=dict(title="Jumlah Offer", gridcolor="#E2EAF5",
                   zeroline=False, rangemode="tozero", title_font=dict(size=10)),
        hovermode="x unified",
        uniformtext_minsize=9, uniformtext_mode="hide",
    )
    return _base_chart(fig, 268, dict(l=49, r=10, t=39,
                                      b=62 if len(weekly) > 8 else 35))


def _severity_group_figure(late: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    if late.empty:
        fig.add_annotation(text="Tidak ada offer terlambat pada filter ini",
                           x=.5, y=.5, showarrow=False)
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        return _base_chart(fig, 278)

    counts = late.groupby(["business_group", "_severity"]).size().unstack(fill_value=0)
    for label in SEVERITY:
        if label not in counts:
            counts[label] = 0
    counts = counts[list(SEVERITY)]
    order = {name: i for i, name in enumerate(GROUP_ORDER)}
    groups = sorted(counts.index.tolist(), key=lambda s: (order.get(s, 999), s))
    counts = counts.reindex(groups)
    totals = counts.sum(axis=1)
    for label in SEVERITY:
        pct = 100 * counts[label] / totals
        fig.add_trace(go.Bar(
            x=pct.tolist(), y=groups, orientation="h", name=label,
            marker_color=SEVERITY_COLORS[label],
            text=[_percent(p) if p >= 12 else "" for p in pct],
            textposition="inside", insidetextanchor="middle",
            textfont=dict(color="#FFFFFF", size=10,
                          family="Arial, sans-serif"),
            customdata=[[_count(n), _count(t), _percent(p, 2)] for n,t,p in zip(counts[label], totals, pct)],
            hovertemplate=("%{y}<br>" + label + ": %{customdata[0]} dari %{customdata[1]} offer terlambat"
                           "<br>Proporsi: %{customdata[2]}<extra></extra>"),
        ))
    fig.update_layout(
        barmode="stack", legend=dict(orientation="h", x=0, y=1.19,
                                     font=dict(size=10)),
        xaxis=dict(range=[0, 100], ticksuffix="%", showgrid=True,
                   gridcolor="#E2EAF5", title="% dari offer terlambat",
                   title_font=dict(size=10), tickfont=dict(size=9)),
        yaxis=dict(autorange="reversed", showgrid=False,
                   tickfont=dict(size=10), automargin=True),
    )
    height = 278 if len(groups) <= 5 else max(278, 40 * len(groups) + 75)
    return _base_chart(fig, height, dict(l=100, r=12, t=42, b=42))


def _critical_rank(frame: pd.DataFrame, level: str) -> pd.DataFrame:
    fields = ["cob"] if level == "COB" else ["class_name"] if level == "CLASS" else ["cob", "class_name"]
    data = frame.assign(_critical=frame["_severity"].eq("Critical"))
    result = data.groupby(fields, dropna=False).agg(total=("_valid", "size"), valid=("_valid", "sum"), late=("_late", "sum"), count=("_critical", "sum")).reset_index()
    result = result.loc[result["count"].gt(0)].copy()
    result["label"] = result["cob"] + " · " + result["class_name"] if len(fields) == 2 else result[fields[0]]
    result["critical_rate"] = 100 * result["count"] / result["valid"]
    result["late_rate"] = 100 * result["late"] / result["valid"]
    return result.sort_values(["count", "label"], ascending=[False, True]).head(10)


def _rank_figure(rank: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    if rank.empty:
        fig.add_annotation(text="Belum ada offer Critical (>6 jam)",
                           x=.5, y=.5, showarrow=False)
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        return _base_chart(fig, 256)
    data = rank.iloc[::-1]
    maximum = int(data["count"].max())
    fig.add_trace(go.Bar(
        x=data["count"], y=data["label"], orientation="h",
        marker_color="#E44755", showlegend=False,
        text=[_count(v) for v in data["count"]],
        textposition="outside", textfont=dict(size=10, color=NAVY),
        cliponaxis=False,
        customdata=[[_count(t), _count(v), _count(l), _count(c), _percent(r, 2), _percent(lr, 2)] for t,v,l,c,r,lr in zip(data["total"], data["valid"], data["late"], data["count"], data["critical_rate"], data["late_rate"])],
        hovertemplate="<b>%{y}</b><br>Total Offer: %{customdata[0]}<br>Offer valid: %{customdata[1]}<br>Late: %{customdata[2]} (%{customdata[5]})<br>Critical: %{customdata[3]} (%{customdata[4]} dari valid)<extra></extra>",
    ))
    fig.update_layout(
        xaxis=dict(range=[0, maximum * 1.20 + 1], showgrid=True,
                   gridcolor="#EDF2F8", title="Jumlah Offer Critical",
                   title_font=dict(size=10)),
        yaxis=dict(showgrid=False, tickfont=dict(size=9), automargin=True),
        bargap=.25,
    )
    return _base_chart(fig, 256, dict(l=136, r=30, t=8, b=30))


# -----------------------------------------------------------------------------
# 4. TABEL EXCEPTION DAN INSIGHTS
# -----------------------------------------------------------------------------

def _detail(late: pd.DataFrame) -> pd.DataFrame:
    """Per-offer, bukan rata-rata grup: Severity selalu benar untuk barisnya."""
    if late.empty:
        return pd.DataFrame(columns=["Business Group", "COB", "CLASS", "Entry Time (jam)",
                                     "Delay Beyond NES (jam)", "Severity Level", "Periode"])
    ordered = late.sort_values("_hours", ascending=False, kind="stable").copy()
    result = pd.DataFrame({
        "Business Group": ordered["business_group"].astype(str).to_numpy(),
        "COB": ordered["cob"].astype(str).to_numpy(),
        "CLASS": ordered["class_name"].astype(str).to_numpy(),
        "Entry Time (jam)": ordered["_hours"].astype(float).to_numpy(),
        "Delay Beyond NES (jam)": ordered["_delay"].astype(float).to_numpy(),
        "Severity Level": ordered["_severity"].astype(str).to_numpy(),
        "Periode": [
            _week_label(m, w) for m, w in zip(
                ordered["month"], ordered["operational_week"])
        ],
    })
    # ID asli ditampilkan hanya jika pipeline menyediakannya.
    for source in ("offer_id", "no_offer", "quotation_no", "no_quotation", "reference_no"):
        if source in ordered.columns:
            result.insert(0, "Offer ID", ordered[source].map(_offer_id_text).to_numpy())
            break
    return result.reset_index(drop=True)


def _offer_id_text(value: object) -> str:
    """Hapus akhiran .0 dari ID numerik tanpa merusak ID teks/leading zero."""
    if pd.isna(value):
        return ""
    if isinstance(value, (int, float, np.integer, np.floating)):
        number = float(value)
        if math.isfinite(number) and number.is_integer():
            return str(int(number))
    result = str(value).strip()
    match = re.fullmatch(r"([0-9]+)\.0+", result)
    return match.group(1) if match else result


def _interactive_exception_table(table: pd.DataFrame) -> str:
    """Self-contained interactive navy table: filter, search, sort, paginate.

    Rendered by Streamlit's built-in HTML component, no third-party package.
    Uses textContent for data cells to avoid HTML injection.
    """
    cols = ["No", *table.columns.tolist()]
    rows = []
    numeric_cols = {"No", "Entry Time (jam)", "Delay Beyond NES (jam)"}
    for idx, row in enumerate(table.itertuples(index=False, name=None), start=1):
        values = [idx]
        for col, raw in zip(table.columns, row):
            if pd.isna(raw):
                values.append("")
            elif col in numeric_cols:
                values.append(float(raw))
            else:
                values.append(str(raw))
        rows.append(values)

    # Safe to embed into <script>: no literal '<' can terminate script.
    js_cols = json.dumps(cols, ensure_ascii=False).replace('<', r'\u003c')
    js_rows = json.dumps(rows, ensure_ascii=False).replace('<', r'\u003c')
    js_numeric = json.dumps([i for i, col in enumerate(cols) if col in numeric_cols])
    template = r"""<!doctype html>
<html lang="id"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<style>
*{box-sizing:border-box}html,body{margin:0;padding:0;background:transparent;color:#10284d;
font-family:Inter,'Segoe UI',Arial,sans-serif;font-size:12px}
.toolbar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:0 0 10px}
.toolbar input,.toolbar select{height:33px;border:1px solid #C7D9EB;border-radius:7px;
background:#fff;color:#17345D;padding:0 10px;outline:none;font-size:12px;min-width:0}
.toolbar input:focus,.toolbar select:focus{border-color:#0E64AD;box-shadow:0 0 0 2px #DCECFB}
.toolbar .search{flex:1 1 185px;min-width:155px}
.toolbar select{flex:0 1 140px;max-width:160px}
.toolbar button,.pager button{height:32px;border:1px solid #C7D9EB;border-radius:7px;
background:#F3F8FD;color:#0B4279;padding:0 10px;cursor:pointer;font-weight:700}
.toolbar button:hover,.pager button:not(:disabled):hover{background:#DDECFB}
.table-wrap{width:100%;overflow:auto;max-height:285px;border:1px solid #C7D9EB;border-radius:8px}
table{width:100%;min-width:825px;border-collapse:separate;border-spacing:0;table-layout:auto}
thead th{background:linear-gradient(180deg,#145B9D 0%,#0B315E 100%);color:white;
font-size:11px;font-weight:800;text-align:center;padding:10px 7px;
white-space:nowrap;cursor:pointer;user-select:none;position:sticky;top:0;z-index:2;
border-right:1px solid #608DB9}
thead th:last-child{border-right:0}thead th:hover{background:#1667A9}
thead th:focus-visible{outline:2px solid #FFB944;outline-offset:-3px}
.arrow{font-size:9px;margin-left:4px;color:#C8E6FF}
tbody td{padding:8px 8px;line-height:1.25;text-align:center;white-space:nowrap;
max-width:210px;overflow:hidden;text-overflow:ellipsis;
border-right:1px solid #D7E4F2;border-bottom:1px solid #D7E4F2}
tbody td:last-child{border-right:0}tbody tr:nth-child(even){background:#EDF5FE}
tbody tr:nth-child(odd){background:#FFF}tbody tr:hover{background:#DDEDFC}
tbody tr:last-child td{border-bottom:0}
td.num{font-variant-numeric:tabular-nums;text-align:right;color:#123A68;font-weight:700}
td.seq{text-align:center;color:#58718E}
td.id{color:#0C3E77;font-weight:700}
.sev{display:inline-block;padding:4px 10px;border-radius:99px;min-width:70px;
font-size:10px;font-weight:800;line-height:1.2}
.sev.Moderate{background:#FFF0C7;color:#8A5A08}
.sev.High{background:#FFE1CA;color:#A34C1C}
.sev.Critical{background:#FBDCE4;color:#B92D47}
.empty{text-align:center!important;color:#657B92;padding:22px!important}
.footer{display:flex;align-items:center;justify-content:space-between;gap:8px;
margin-top:10px;color:#58718E;font-size:11px}
.pager{display:flex;align-items:center;gap:7px}.pager button{height:29px}
.pager button:disabled{opacity:.4;cursor:default}
@media(max-width:720px){.toolbar select{max-width:none;flex:1 1 115px}
.toolbar .search{flex-basis:100%}.footer{flex-wrap:wrap}}
</style></head><body>
<div class="toolbar">
  <input id="search" class="search" type="search" placeholder="Cari Offer ID, COB, CLASS..." aria-label="Cari data"/>
  <select id="group" aria-label="Filter Business Group"><option value="">Semua Business Group</option></select>
  <select id="severity" aria-label="Filter Severity"><option value="">Semua Severity</option></select>
  <button id="reset" type="button">Reset</button>
</div>
<div class="table-wrap"><table aria-label="NES Exception Detail">
  <thead><tr id="head"></tr></thead><tbody id="body"></tbody>
</table></div>
<div class="footer"><span id="summary"></span>
  
</div>
<script>
'use strict';
const COLS=__COLS__;
const ROWS=__ROWS__;
const NUMERIC=new Set(__NUMERIC__);
const groupCol=COLS.indexOf('Business Group');
const severityCol=COLS.indexOf('Severity Level');
const sortDefault=COLS.indexOf('Delay Beyond NES (jam)');
let sortCol=sortDefault, sortDesc=true;

const byId=id=>document.getElementById(id);
const numberFmt=new Intl.NumberFormat('id-ID',{minimumFractionDigits:2,maximumFractionDigits:2});
const lower=x=>String(x??'').toLocaleLowerCase('id-ID');
const pretty=(value,col)=>NUMERIC.has(col)&&col!==0?numberFmt.format(Number(value)):String(value??'');
function addOptions(id,col){
  if(col<0)return;
  const select=byId(id);
  const values=[...new Set(ROWS.map(r=>String(r[col]??'')).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'id'));
  for(const v of values){const o=document.createElement('option');o.value=v;o.textContent=v;select.appendChild(o);}
}
addOptions('group',groupCol);addOptions('severity',severityCol);
const head=byId('head');
COLS.forEach((col,i)=>{
  const th=document.createElement('th');th.tabIndex=0;th.setAttribute('role','button');
  th.setAttribute('aria-label','Urutkan berdasarkan '+col);
  const title=document.createElement('span');title.textContent=col;th.appendChild(title);
  const arrow=document.createElement('span');arrow.className='arrow';arrow.id='arrow'+i;th.appendChild(arrow);
  const change=()=>{if(sortCol===i){sortDesc=!sortDesc;}else{sortCol=i;sortDesc=NUMERIC.has(i);}
    render();};
  th.addEventListener('click',change);
  th.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();change();}});
  head.appendChild(th);
});
function selected(){
  const q=lower(byId('search').value.trim());
  const group=byId('group').value, severity=byId('severity').value;
  const found=ROWS.filter(r=>(!group||r[groupCol]===group)&&
    (!severity||r[severityCol]===severity)&&
    (!q||r.some(v=>lower(v).includes(q))));
  found.sort((a,b)=>{
    const va=a[sortCol],vb=b[sortCol];
    const result=NUMERIC.has(sortCol)?Number(va)-Number(vb):String(va).localeCompare(String(vb),'id',{numeric:true});
    return sortDesc?-result:result;
  });
  return found;
}
function render(){
  const rows=selected(); const start=0, from=0, chunk=rows;
  const tbody=byId('body');tbody.replaceChildren();const fragment=document.createDocumentFragment();
  if(!chunk.length){const tr=document.createElement('tr');const td=document.createElement('td');
    td.colSpan=COLS.length;td.className='empty';td.textContent='Tidak ada data yang sesuai filter.';
    tr.appendChild(td);fragment.appendChild(tr);}
  for(const row of chunk){const tr=document.createElement('tr');
    row.forEach((value,i)=>{const td=document.createElement('td');
      if(NUMERIC.has(i))td.classList.add(i===0?'seq':'num');
      if(COLS[i]==='Offer ID')td.classList.add('id');
      if(i===severityCol){const badge=document.createElement('span');
        badge.className='sev '+String(value);badge.textContent=String(value);td.appendChild(badge);}
      else{td.textContent=pretty(value,i);td.title=String(value??'');}
      tr.appendChild(td);});fragment.appendChild(tr);}
  tbody.appendChild(fragment);
 byId('summary').textContent=rows.length?`Menampilkan ${from+1}–${from+chunk.length} dari ${rows.length.toLocaleString('id-ID')} offer`:'0 offer ditemukan';
  COLS.forEach((_,i)=>{byId('arrow'+i).textContent=i===sortCol?(sortDesc?' ▼':' ▲'):' ⇅';});
}
for(const id of ['search','group','severity']){
  byId(id).addEventListener(id==='search'?'input':'change',()=>{render();});
}
byId('reset').addEventListener('click',()=>{byId('search').value='';byId('group').value='';
  byId('severity').value='';sortCol=sortDefault;sortDesc=true;render();});
render();
</script></body></html>"""
    return (template.replace('__COLS__', js_cols)
                    .replace('__ROWS__', js_rows)
                    .replace('__NUMERIC__', js_numeric))


def _insight_html(tone: str, icon: str, title: str, text: str) -> str:
    return (f'<div class="nes-cmp-insight {tone}">{_svg(icon)}<div>'
            f'<strong>{escape(title)}</strong><span>{escape(text)}</span>'
            '</div></div>')


def _insights(stats: dict, old: dict | None, frame: pd.DataFrame) -> list[str]:
    late = frame.loc[frame["_late"]]
    if not stats["valid"]:
        compliance_text = "Belum ada Entry Time valid untuk menghitung compliance NES."
        severity_text = "Severity tidak dapat dinilai tanpa Entry Time valid."
        priority_text = "Prioritas Critical belum dapat ditentukan."
    else:
        compliance_text = (f'{_percent(stats["rate"], 2)} offer memenuhi NES '
                           f'({_count(stats["compliant"])} dari {_count(stats["valid"])} offer valid); '
                           f'{_count(stats["late"])} offer melampaui target 3 jam.')
        if late.empty:
            severity_text = "Tidak ada offer >3 jam di antara offer valid pada filter ini."
            priority_text = "Tidak ada offer Critical pada data valid yang dipilih."
        else:
            severity_text = (f'{_count(stats["critical"])} dari {_count(stats["late"])} offer terlambat '
                             f'({_percent(100*stats["critical"]/stats["late"], 2)}) termasuk Critical (Entry Time >6 jam).')
            rank = _critical_rank(frame, "COB + CLASS")
            if rank.empty:
                priority_text = "Tidak ada kasus Critical (>6 jam) pada filter ini."
            else:
                top = rank.iloc[0]
                priority_text = (f'{top["label"]}: {_count(top["count"])} Critical dari {_count(top["valid"])} offer valid '
                                 f'({_percent(top["critical_rate"], 2)}); total {_count(top["total"])} offer, '
                                 f'late {_percent(top["late_rate"], 2)} dari valid. Termasuk kontributor Critical terbesar berdasarkan jumlah, bukan peringkat risiko.')

    return [
        _insight_html("blue", "shield", "Compliance Insight", compliance_text),
        _insight_html("gold", "bars", "Delay Severity Insight", severity_text),
        _insight_html("pink", "warning", "Priority Attention", priority_text),
    ]


# -----------------------------------------------------------------------------
# 5. RENDER — dipanggil oleh st.Page(compliance.render) di app.py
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
        frame = _prepare(offers)
    except ValueError as error:
        st.error(str(error))
        return

    stats = _metrics(frame)
    old = _comparison(all_offers, filters)
    late = frame.loc[frame["_late"]].copy()
    valid = frame.loc[frame["_valid"]].copy()

    # 4 KPI: data dinamis dan delta hanya jika periode pembanding tersedia.
    kpis = [
        ("shield", "NES Compliance Rate", _percent(stats["rate"], 2),
         f'{_count(stats["compliant"])} dari {_count(stats["valid"])} offer valid ≤{_decimal(TARGET, 0)} jam',
         _delta(stats["rate"], old["rate"] if old else None,
                kind="pp", higher_better=True)),
        ("clock", "Total Late Offers", _count(stats["late"]),
         f'Jumlah offer dengan Entry Time >{_decimal(TARGET, 0)} jam',
         _delta(stats["late"], old["late"] if old else None,
                kind="count", higher_better=False)),
        ("timer", "Avg Delay Beyond NES",
         _decimal(stats["avg_delay"]) + " jam" if pd.notna(stats["avg_delay"]) else "—",
         f"Median: {_decimal(stats['median_delay'])} jam · offer terlambat" if not late.empty else "Median: —",
         _delta(stats["avg_delay"], old["avg_delay"] if old else None,
                kind="hours", higher_better=False)),
        ("warning", "Critical Late Offers", _count(stats["critical"]),
         "Jumlah offer dengan Entry Time >6 jam (analisis internal)",
         _delta(stats["critical"], old["critical"] if old else None,
                kind="count", higher_better=False)),
    ]
    for col, values in zip(st.columns(4, gap="small"), kpis):
        with col:
            st.markdown(_kpi(*values), unsafe_allow_html=True)

    # BARIS 1: interactive official donut + weekly stacked bars.
    st.markdown('<div style="height:12px"></div>', unsafe_allow_html=True)
    left, right = st.columns([1.03, 1.37], gap="medium", vertical_alignment="top")
    official_counts = valid["_official"].value_counts().reindex(OFFICIAL, fill_value=0)
    with left:
        with st.container(key="nes_cmp_official_card"):
            st.markdown(_heading("pie", "NES Entry Time Distribution",
                        "Aturan kantor: ≤1 jam · >1–3 jam · >3 jam"),
                        unsafe_allow_html=True)
            pie_col, legend_col = st.columns([1.13, 0.87], gap="small",
                                             vertical_alignment="center")
            with pie_col:
                st.plotly_chart(
                    _donut_figure(official_counts.astype(int).tolist(), OFFICIAL,
                                  OFFICIAL_COLORS, _count(stats["valid"]), "Offer Valid"),
                    width="stretch", key="nes_cmp_official_donut",
                    config={"displaylogo": False, "displayModeBar": False},
                )
            with legend_col:
                st.markdown(_donut_legend(official_counts.astype(int).tolist(),
                                          OFFICIAL, OFFICIAL_COLORS),
                            unsafe_allow_html=True)
    with right:
        with st.container(key="nes_cmp_weekly_card"):
            st.markdown(_heading("trend", "Weekly NES Entry Time Trend",
                        "Tinggi batang = jumlah offer · label = % per minggu · hover = jumlah"),
                        unsafe_allow_html=True)
            st.plotly_chart(
                _weekly_figure(_weekly(frame)), width="stretch",
                key="nes_cmp_weekly_trend",
                config={"displaylogo": False, "displayModeBar": False},
            )

    # BARIS 2: internal severity analysis for late offers only.
    st.markdown('<div style="height:12px"></div>', unsafe_allow_html=True)
    left, middle, right = st.columns([1.03, 1.05, 1.02], gap="medium",
                                    vertical_alignment="top")
    severity_counts = late["_severity"].value_counts().reindex(SEVERITY, fill_value=0)
    with left:
        with st.container(key="nes_cmp_severity_card"):
            st.markdown(_heading("timer", "Late Offer Severity Distribution",
                        "Hanya offer >3 jam · klasifikasi internal"),
                        unsafe_allow_html=True)
            pie_col, legend_col = st.columns([1.12, 0.88], gap="small",
                                             vertical_alignment="center")
            with pie_col:
                st.plotly_chart(
                    _donut_figure(severity_counts.astype(int).tolist(), SEVERITY,
                                  SEVERITY_COLORS, _count(stats["late"]),
                                  "Late Offers", severity=True),
                    width="stretch", key="nes_cmp_severity_donut",
                    config={"displaylogo": False, "displayModeBar": False},
                )
            with legend_col:
                st.markdown(_donut_legend(severity_counts.astype(int).tolist(),
                                          SEVERITY, SEVERITY_COLORS),
                            unsafe_allow_html=True)
            st.caption("Moderate: >3–4 jam · High: >4–6 jam · Critical: >6 jam "
                       "(kategori internal, bukan aturan resmi NES).")
    with middle:
        with st.container(key="nes_cmp_groups_card"):
            st.markdown(_heading("layers", "Severity by Business Group",
                        "Komposisi Moderate / High / Critical dari offer >3 jam"),
                        unsafe_allow_html=True)
            st.plotly_chart(
                _severity_group_figure(late), width="stretch",
                key="nes_cmp_group_severity",
                config={"displaylogo": False, "displayModeBar": False},
            )
    with right:
        with st.container(key="nes_cmp_rank_card"):
            st.markdown(_heading("bars", "Top 10 Critical Delay Contributors",
                        "Kategori dengan offer Critical (>6 jam) terbanyak"),
                        unsafe_allow_html=True)
            level = st.selectbox("Tampilkan berdasarkan", ["COB + CLASS", "COB", "CLASS"],
                                 key="nes_cmp_rank_level", label_visibility="collapsed")
            st.plotly_chart(
                _rank_figure(_critical_rank(frame, level)), width="stretch",
                key="nes_cmp_critical_rank",
                config={"displaylogo": False, "displayModeBar": False},
            )

    # BARIS 3: ONE styled table, interactive in place (no duplicate).
    st.markdown('<div style="height:12px"></div>', unsafe_allow_html=True)
    table = _detail(late)
    detail_col, insight_col = st.columns([1.68, 1.0], gap="medium",
                                        vertical_alignment="top")
    with detail_col:
        with st.container(key="nes_cmp_table_card"):
            st.markdown(
                _heading("table", "NES Exception Detail",
                         f'Daftar offer dengan Entry Time >{_decimal(TARGET, 0)} jam '
                         '(klik header untuk sort, cari atau filter langsung di tabel)'),
                unsafe_allow_html=True,
            )
            if table.empty:
                st.info("Tidak ada offer >3 jam pada filter ini.")
            else:
                components.html(_interactive_exception_table(table), height=365,
                                scrolling=True)
                st.download_button(
                    "⬇ Unduh seluruh NES Exception Detail (CSV)",
                    data=table.to_csv(index=False).encode("utf-8-sig"),
                    file_name="NES_Compliance_Exceptions.csv", mime="text/csv",
                    key="nes_cmp_download_exceptions",
                )
    with insight_col:
        insight_html = _insights(stats, old, frame)
        st.markdown(
            '<div class="nes-cmp-insights-card">'
            + _heading("bulb", "NES Insights",
                       "Temuan utama terkait kepatuhan NES dan keterlambatan")
            + '<div class="nes-cmp-insights-list">'
            + ''.join(insight_html)
            + '</div></div>',
            unsafe_allow_html=True,
        )
