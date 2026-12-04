"""NES Dashboard — Page 3 / Business Performance.

PENGGUNAAN:
    Ganti SELURUH isi views/business.py dengan file ini.
    app.py, nes/metrics.py, nes/ui.py, dan halaman lain tidak perlu diubah.

Sumber: st.session_state['nes_bundle'].offers (Excel yang diproses app.py).
Filter: st.session_state['nes_filters'] (filter global app.py).

Desain: JPG Business Performance yang disepakati (navy, 4 KPI, combo chart,
compliance, matrix, Top 10 COB/CLASS, insights, dan tabel detail).
Angka pada JPG hanya contoh; SEMUA angka di sini dihitung dari Excel.
"""

from __future__ import annotations

from html import escape
import json
import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from nes.metrics import filter_offers, previous_period_comparison, summarize
from nes.settings import GROUP_ORDER, NES_TARGET_HOURS
from nes.ui import empty_state


# ============================================================
# 1. WARNA DAN GAYA KHUSUS PAGE 3
# ============================================================

NAVY = "#104E90"
NAVY_DARK = "#0A2759"
TEAL = "#04A9A6"
RED = "#E84A59"
AMBER = "#F2AD37"
BLUE = "#2775C8"
INK = "#10254F"

# CSS hanya menggunakan prefix nes-biz agar tidak mengubah Page 1 / Page 2.
PAGE_CSS = r"""
<style>
.nes-biz-kpi {
  height: 96px; box-sizing: border-box; border: 1px solid #BFD7F1;
  border-radius: 16px; background: #fff; box-shadow: 0 2px 5px #173F6920;
  padding: 10px 13px; display: flex; align-items: center; gap: 11px;
  font-family: Inter, "Segoe UI", Arial, sans-serif; overflow: hidden;
}
.nes-biz-kpi-icon {
  width: 59px; height: 59px; flex: 0 0 59px; border-radius: 50%;
  background: #E3F2FF; color: #0758A4; display: flex;
  align-items: center; justify-content: center;
}
.nes-biz-kpi-icon svg {width: 35px; height: 35px; stroke: currentColor;
  stroke-width: 2.1; stroke-linecap: round; stroke-linejoin: round; fill: none;}
.nes-biz-kpi-body {min-width: 0; flex: 1;}
.nes-biz-kpi-label {font-size: 15px; font-weight: 850; line-height: 1.05;
  color: #0B2058; white-space: nowrap;}
.nes-biz-kpi-value {font-size: 31px; line-height: 1.08; font-weight: 850;
  letter-spacing: -.5px; color: #081C52; margin-top: 3px;}
.nes-biz-kpi-sub {font-size: 10.5px; color: #1B3359; font-weight: 600;
  line-height: 1.15; margin-top: 3px;}
.nes-biz-kpi-badge {flex: 0 0 83px; max-width: 83px; min-height: 56px;
  padding: 7px 5px; box-sizing: border-box; border-radius: 11px;
  display: flex; flex-direction: column; justify-content: center;
  align-items: center; text-align: center; background: #E6F8ED; color: #078143;}
.nes-biz-kpi-badge.bad {background: #FFE8EB; color: #C83143;}
.nes-biz-kpi-badge.neutral {background: #EAF2FA; color: #426689;}
.nes-biz-kpi-badge strong {font-size: 15px; font-weight: 850; white-space: nowrap;}
.nes-biz-kpi-badge small {font-size: 9px; line-height: 1.1;
  font-weight: 700; color: #263C56; margin-top: 3px;}

/* Kartu grafik Plotly: tinggi tetap, serasi dengan JPG. */
.st-key-nes_biz_combo_card, .st-key-nes_biz_matrix_card {
  background: #fff !important; border: 1px solid #BFD7F1 !important;
  border-radius: 16px !important; box-shadow: 0 2px 5px #173F6920 !important;
  height: 284px !important; box-sizing: border-box !important;
  padding: 9px 12px 3px !important; overflow: hidden !important;
}
.st-key-nes_biz_combo_card [data-testid="stVerticalBlock"],
.st-key-nes_biz_matrix_card [data-testid="stVerticalBlock"] {gap: 0 !important;}
.st-key-nes_biz_combo_card [data-testid="stPlotlyChart"],
.st-key-nes_biz_matrix_card [data-testid="stPlotlyChart"] {
  margin: 0 !important; padding: 0 !important;
}
.nes-biz-card {box-sizing: border-box; background: #fff;
  border: 1px solid #BFD7F1; border-radius: 16px;
  box-shadow: 0 2px 5px #173F6920; padding: 9px 12px;
  overflow: hidden; font-family: Inter, "Segoe UI", Arial, sans-serif;}
.nes-biz-compliance-card {height: 284px;}
.nes-biz-rank-card {height: 214px;}
.nes-biz-insights-card {min-height: 214px; height:auto;}
.nes-biz-detail-card {height: 187px;}
.nes-biz-heading {display: flex; gap: 10px; align-items: flex-start;
  min-width: 0; color: #071D55;}
.nes-biz-heading svg {width: 29px; height: 29px; flex: 0 0 29px;
  stroke: #0757A5; stroke-width: 2.3; stroke-linecap: round;
  stroke-linejoin: round; fill: none;}
.nes-biz-heading strong {display: block; font-size: 16px;
  line-height: 1.12; font-weight: 850; letter-spacing: -.25px;}
.nes-biz-heading small {display: block; font-size: 11px;
  line-height: 1.18; font-weight: 600; color: #263B60; margin-top: 2px;}
.nes-biz-no-data {display: flex; justify-content: center;
  align-items: center; min-height: 135px; color: #6D849F;
  font-size: 12px; text-align: center;}

/* Compliance: 4 grup + kemungkinan 'Perlu Review'. */
.nes-biz-compliance-list {margin-top: 20px; height: 157px;
  overflow-y: auto; scrollbar-width: thin;}
.nes-biz-compliance-row {display: grid; grid-template-columns: 92px minmax(0, 1fr);
  gap: 7px; align-items: center; height: 37px;}
.nes-biz-compliance-label {font-size: 11px; font-weight: 800;
  color: #12284F; text-align: right; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis;}
.nes-biz-compliance-track {height: 23px; display: flex;
  overflow: hidden; background: #E5EEF8; border-radius: 4px;}
.nes-biz-compliance-ok, .nes-biz-compliance-late {
  display: flex; align-items: center; justify-content: center;
  font-size: 11px; font-weight: 850; color: #fff;
  white-space: nowrap; min-width: 0;
}
.nes-biz-compliance-ok {background: linear-gradient(#1165B1,#0B4385);}
.nes-biz-compliance-late {background: #E94C59;}
.nes-biz-legend {display: flex; gap: 15px; justify-content: center;
  flex-wrap: wrap; margin-top: 9px; font-size: 10px; font-weight: 750; color: #142950;}
.nes-biz-legend i {display: inline-block; width: 12px; height: 12px;
  border-radius: 3px; margin-right: 5px; vertical-align: -2px;}
.nes-biz-valid-note {font-size: 9px; color: #6A7F9B;
  text-align: center; margin-top: 3px;}

/* Top 10: grafik batang horizontal dengan label lengkap saat hover. */
.nes-biz-rank-list {margin-top: 8px; height: 150px; overflow-y: auto;
  scrollbar-width: thin; padding-right: 3px;}
.nes-biz-rank-row {display: grid;
  grid-template-columns: minmax(92px, 135px) minmax(0, 1fr);
  gap: 6px; align-items: center; height: 15px;}
.nes-biz-rank-name {font-size: 10.5px; font-weight: 750; text-align: right;
  color: #112951; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;}
.nes-biz-rank-track {height: 15px; display:flex; align-items:center; gap:4px; padding-right:34px; position:relative;}
.nes-biz-rank-bar {flex-shrink:0; display: block; height: 10px; border-radius: 2px;
  background: linear-gradient(90deg,#1164AD,#0C4D8D);}
.nes-biz-rank-bar.red {background: linear-gradient(90deg,#F16A74,#E84654);}
.nes-biz-rank-count {font-size: 10.5px; font-weight: 850; color: #122950;
  white-space: nowrap;}

/* Tiga insights pastel. */
.nes-biz-insights-list {display: grid; gap: 5px; margin-top: 8px;}
.nes-biz-insight {min-height: 49px; height:auto; box-sizing: border-box; border-radius: 10px;
  display: flex; align-items: center; gap: 12px; padding: 6px 10px;}
.nes-biz-insight.blue {background: #D9EAFF;}
.nes-biz-insight.gold {background: #FFF0C8;}
.nes-biz-insight.pink {background: #FFE3EB;}
.nes-biz-insight svg {width: 30px; height: 30px; flex: 0 0 30px;
  stroke: #0C326C; stroke-width: 2.2; stroke-linecap: round;
  stroke-linejoin: round; fill: none;}
.nes-biz-insight.pink svg {stroke: #DF3041;}
.nes-biz-insight strong {font-size: 12px; font-weight: 850;
  color: #0B2252; display: block; line-height: 1.08;}
.nes-biz-insight span {font-size: 10px; line-height: 1.16;
  font-weight: 600; color: #172E54; display: block; margin-top: 2px;}

/* Tabel detail navy, baris selang-seling, scroll horizontal & vertikal. */
.nes-biz-detail-scroll {height: 128px; overflow: auto; margin-top: 8px;
  border: 1px solid #C6D8EB; border-radius: 6px; scrollbar-width: thin;}
.nes-biz-table {border-collapse: separate; border-spacing: 0;
  width: 100%; min-width: 1160px; color: #112750; font-size: 10px;}
.nes-biz-table thead th {position: sticky; top: 0; z-index: 3;
  background: linear-gradient(#135B9D,#0B3971); color: #fff;
  padding: 5px 6px; text-align: center; font-size: 10px;
  line-height: 1.15; font-weight: 800; white-space: nowrap;
  border-right: 1px solid #7EA6CE;}
.nes-biz-table tbody td {padding: 4px 6px; border-right: 1px solid #D4E1EF;
  border-bottom: 1px solid #D4E1EF; font-weight: 650;
  text-align: center; white-space: nowrap; line-height: 1.16;}
.nes-biz-table tbody tr:nth-child(even) td {background: #ECF4FF;}
.nes-biz-table tbody tr:nth-child(odd) td {background: #fff;}
.nes-biz-table tbody td:nth-child(2), .nes-biz-table tbody td:nth-child(3),
.nes-biz-table tbody td:nth-child(4) {text-align: left;}
.nes-biz-table .nes-biz-status-ok {background: #D9F5E3 !important;
  color: #087337; font-weight: 850;}
.nes-biz-table .nes-biz-status-bad {background: #FFE0E6 !important;
  color: #C42D3C; font-weight: 850;}
.nes-biz-table .nes-biz-status-na {background: #EAF0F7 !important;
  color: #63768F; font-weight: 800;}
.nes-biz-detail-note {color: #5D7794; font-size: 9px; margin-top: 3px;}

@media (max-width: 1330px) {
  .nes-biz-kpi-icon {width: 45px; height: 45px; flex-basis: 45px;}
  .nes-biz-kpi-icon svg {width: 28px; height: 28px;}
  .nes-biz-kpi-label {font-size: 12px;}
  .nes-biz-kpi-value {font-size: 26px;}
  .nes-biz-kpi-sub {font-size: 9px;}
  .nes-biz-kpi-badge {flex-basis: 70px; max-width: 70px;}
  .nes-biz-kpi-badge strong {font-size: 12px;}
  .nes-biz-heading strong {font-size: 13px;}
  .nes-biz-heading small {font-size: 10px;}
  .nes-biz-compliance-row {grid-template-columns: 73px minmax(0,1fr);}
  .nes-biz-compliance-label {font-size: 9px;}
  .nes-biz-rank-row {grid-template-columns: 94px minmax(0,1fr);}
  .nes-biz-rank-name {font-size: 9px;}
}
@media (max-width: 900px) {
  .nes-biz-kpi {height: 106px;}
  .nes-biz-kpi-badge {flex-basis: 75px; max-width: 75px;}
  .st-key-nes_biz_combo_card, .st-key-nes_biz_matrix_card {height: auto !important;
    min-height: 284px !important;}
  .nes-biz-compliance-card, .nes-biz-rank-card,
  .nes-biz-insights-card, .nes-biz-detail-card {height: auto; min-height: 210px;}
  .nes-biz-compliance-list {height: auto; max-height: 170px;}
  .nes-biz-detail-scroll {height: 180px;}
}

/* Page 3: satu tabel detail interaktif navy, tanpa tabel duplikat. */
.st-key-nes_biz_table_card {
  box-sizing:border-box!important;background:#fff!important;
  border:1px solid #BFD7F1!important;border-radius:16px!important;
  box-shadow:0 2px 5px #173F6920!important;
  padding:12px 14px!important;min-width:0!important;
  height:auto!important;overflow:visible!important;
}
.st-key-nes_biz_table_card [data-testid="stVerticalBlock"] {gap:.45rem!important;}
.st-key-nes_biz_table_card iframe {border:0!important;}
.st-key-nes_biz_table_card [data-testid="stDownloadButton"] button {
  min-height:33px!important;height:33px!important;
  background:#F1F7FF!important;color:#0B3971!important;
  border:1px solid #BFD7F1!important;border-radius:8px!important;
  font-size:12px!important;font-weight:750!important;
}
.nes-biz-table-note{font-size:10px;color:#5D7794;line-height:1.4;margin-top:2px}
</style>
"""


# ============================================================
# 2. UTILITAS FORMAT, SVG, DAN KOMPONEN
# ============================================================

def _integer(value: object) -> str:
    if pd.isna(value):
        return "—"
    return f"{int(value):,}".replace(",", ".")


def _decimal(value: object, digits: int = 2) -> str:
    if pd.isna(value):
        return "—"
    return f"{float(value):.{digits}f}".replace(".", ",")


def _percent(value: object) -> str:
    return "—" if pd.isna(value) else f"{_decimal(value, 1)}%"


def _nice_label(value: object) -> str:
    """Judul rapi untuk label visual; tidak mengubah nilai kategori asli."""
    text = str(value).strip()
    if text == "Perlu Review":
        return text
    if text.upper() == "NON MARINE":
        return "NON MARINE"
    if text.upper() in GROUP_ORDER:
        return text.upper()
    if text == "Tidak Tersedia":
        return text
    # Akronim pendek tetap kapital; label panjang memakai Title Case.
    return text if len(text) <= 4 and text.isupper() else text.title()


ICONS = {
    "layers": '<path d="m12 2 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5M3 17l9 5 9-5"/>',
    "briefcase": '<rect x="3" y="7" width="18" height="14" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 12h18M10 12v3h4v-3"/>',
    "list": '<path d="M9 6h12M9 12h12M9 18h12"/><circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="18" r="1"/>',
    "shield": '<path d="M12 2 21 6v6c0 5-3.5 8.3-9 10-5.5-1.7-9-5-9-10V6z"/><path d="m8 12 3 3 5-6"/>',
    "bars": '<path d="M4 20v-6h3v6M11 20V9h3v11M18 20V4h3v16"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/><path d="m12 12 8-8"/>',
    "matrix": '<circle cx="5" cy="5" r="2"/><circle cx="19" cy="5" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/><path d="M7 6l10 11M7 18 17 6"/>',
    "table": '<rect x="2" y="3" width="20" height="18" rx="2"/><path d="M2 9h20M8 9v12M2 15h20"/>',
    "bulb": '<path d="M9 18h6M10 22h4M9 14a7 7 0 1 1 6 0c-1.2 1-1.5 2-1.5 4h-3c0-2-.3-3-1.5-4Z"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/>',
    "trend": '<path d="M3 17 9 11l4 4 8-9M15 6h6v6"/>',
    "warning": '<path d="m12 3 10 18H2L12 3Z"/><path d="M12 9v5M12 18h.01"/>',
}


def _svg(icon: str) -> str:
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[icon]}</svg>'


def _heading(icon: str, title: str, subtitle: str) -> str:
    return (
        '<div class="nes-biz-heading">' + _svg(icon)
        + '<div><strong>' + escape(title) + '</strong>'
        + '<small>' + escape(subtitle) + '</small></div></div>'
    )


def _kpi(icon: str, label: str, value: str, subtitle: str,
         delta: str, delta_tone: str) -> str:
    comparison_caption = (
        "data pembanding tidak tersedia" if delta == "—"
        else "vs. periode sebelumnya"
    )
    return (
        '<div class="nes-biz-kpi">'
        + '<div class="nes-biz-kpi-icon">' + _svg(icon) + '</div>'
        + '<div class="nes-biz-kpi-body">'
        + f'<div class="nes-biz-kpi-label">{escape(label)}</div>'
        + f'<div class="nes-biz-kpi-value">{escape(value)}</div>'
        + f'<div class="nes-biz-kpi-sub">{escape(subtitle)}</div></div>'
        + f'<div class="nes-biz-kpi-badge {escape(delta_tone)}">'
        + f'<strong>{escape(delta)}</strong><small>{escape(comparison_caption)}</small></div>'
        + '</div>'
    )


# ============================================================
# 3. PERHITUNGAN DINAMIS: GROUP, COB, CLASS
# ============================================================

def _prepare_summary(offers: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Satu baris offer tetap satu observasi. Missing Entry Time bukan late."""
    columns = by + ["offers", "valid", "ok", "late", "avg", "compliance"]
    if offers.empty:
        return pd.DataFrame(columns=columns)

    frame = offers.copy()
    for field in ("business_group", "cob", "class_name"):
        frame[field] = frame[field].fillna("").astype(str).str.strip()
        frame[field] = frame[field].mask(frame[field].eq(""), "Tidak Tersedia")

    frame["_valid_hours"] = pd.to_numeric(
        frame["entry_time_hours"], errors="coerce"
    ).where(frame["entry_valid"].astype(bool))

    result = frame.groupby(by, dropna=False, sort=False).agg(
        offers=("entry_valid", "size"),
        valid=("entry_valid", "sum"),
        ok=("compliant", "sum"),
        late=("late", "sum"),
        avg=("_valid_hours", "mean"),
    ).reset_index()

    for col in ("offers", "valid", "ok", "late"):
        result[col] = result[col].astype(int)
    result["compliance"] = np.where(
        result["valid"] > 0,
        100 * result["ok"] / result["valid"].clip(lower=1),
        np.nan,
    )
    return result[columns]


def _group_summary(offers: pd.DataFrame) -> pd.DataFrame:
    result = _prepare_summary(offers, ["business_group"])
    order = {name: i for i, name in enumerate(GROUP_ORDER)}
    result["_order"] = result["business_group"].map(
        lambda name: order.get(name, len(order) + 1)
    )
    return result.sort_values(["_order", "business_group"]).drop(columns="_order")


def _active_categories(offers: pd.DataFrame, field: str) -> int:
    if offers.empty:
        return 0
    values = offers[field].fillna("").astype(str).str.strip()
    return int(values.loc[values.ne("")].nunique())


def _deltas(all_offers: pd.DataFrame, current: pd.DataFrame,
            filters: dict) -> list[tuple[str, str]]:
    """Deltas hanya bila ada periode pembanding yang benar-benar tersedia."""
    comp = previous_period_comparison(all_offers, filters)
    if comp is None:
        return [("—", "neutral")] * 4

    previous = filter_offers(
        all_offers, {**filters, "months": comp["months"]}
    )
    old = summarize(previous)
    now = summarize(current)

    if old["offers"]:
        diff = (now["offers"] - old["offers"]) / old["offers"] * 100
        total_delta = (f"{'↑' if diff > 0 else '↓' if diff < 0 else '→'} "
                       f"{_percent(abs(diff))}",
                       "good" if diff > 0 else "bad" if diff < 0 else "neutral")
    else:
        total_delta = ("—", "neutral")

    def category_delta(field: str) -> tuple[str, str]:
        d = _active_categories(current, field) - _active_categories(previous, field)
        return (f"{'+' if d > 0 else ''}{d}",
                "good" if d > 0 else "bad" if d < 0 else "neutral")

    if pd.notna(now["compliance"]) and pd.notna(old["compliance"]):
        d = now["compliance"] - old["compliance"]
        compliance_delta = (
            f"{'↑' if d > 0 else '↓' if d < 0 else '→'} {_decimal(abs(d), 1)} p.p.",
            "good" if d > 0 else "bad" if d < 0 else "neutral",
        )
    else:
        compliance_delta = ("—", "neutral")

    return [total_delta, category_delta("cob"),
            category_delta("class_name"), compliance_delta]


# ============================================================
# 4. COMBO CHART: TOTAL OFFER + AVERAGE ENTRY TIME
# ============================================================

def _combo_figure(groups: pd.DataFrame) -> go.Figure:
    labels = groups["business_group"].map(_nice_label).tolist()
    n = len(groups)
    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=labels, y=groups["offers"], yaxis="y2",
        name="Total Offer", marker_color=NAVY,
        marker_line=dict(color="#083E7C", width=0.6),
        text=[_integer(v) for v in groups["offers"]],
        textposition="inside", insidetextanchor="middle",
        textfont=dict(color="white", size=11, family="Arial Black, Arial"),
        customdata=groups["valid"],
        hovertemplate="%{x}<br>Total Offer: %{y:,.0f}"
                      "<br>Entry Time valid: %{customdata:,.0f}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=labels, y=groups["avg"], name="Avg Entry Time",
        mode="lines+markers+text" if n <= 7 else "lines+markers",
        line=dict(color=TEAL, width=3),
        marker=dict(color="white", size=10, line=dict(color=TEAL, width=3)),
        text=[_decimal(v) for v in groups["avg"]],
        textposition="top center", textfont=dict(color="#0E4382", size=11),
        hovertemplate="%{x}<br>Average Entry Time: %{y:.2f} jam<extra></extra>",
        connectgaps=False,
    ))
    fig.add_trace(go.Scatter(
        x=[None], y=[None], name=f"Target NES: {_decimal(NES_TARGET_HOURS, 0)} jam",
        mode="lines", line=dict(color=RED, dash="dash", width=2),
        hoverinfo="skip", showlegend=True,
    ))
    fig.add_hline(
        y=NES_TARGET_HOURS, line_color=RED, line_dash="dash", line_width=2,
        annotation_text=f"Target NES: {_decimal(NES_TARGET_HOURS, 0)} jam",
        annotation_position="top right",
        annotation_font=dict(color="#DF3041", size=10),
    )

    max_avg = pd.to_numeric(groups["avg"], errors="coerce").dropna()
    max_y = max(4.0, math.ceil(float(max_avg.max()) + 0.5)) if len(max_avg) else 4.0
    max_offer = max(1.0, float(groups["offers"].max()))
    max_y2 = math.ceil(max_offer * 1.28 / 100) * 100

    fig.update_layout(
        height=229, template="plotly_white", barmode="overlay", bargap=.25,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=48, r=55, t=45, b=35),
        font=dict(family="Inter, Segoe UI, Arial", color=INK, size=10),
        hoverlabel=dict(bgcolor="#103A6D", font=dict(color="white")),
        legend=dict(orientation="h", x=0.0, y=1.33, font=dict(size=10),
                    bgcolor="rgba(255,255,255,0)"),
        yaxis=dict(title="Avg Entry Time (jam) · target 3", range=[0, max_y],
                   gridcolor="#DFEAF5", zeroline=False,
                   title_font=dict(size=10), tickfont=dict(size=10)),
        yaxis2=dict(title="Jumlah Offer", overlaying="y", side="right",
                    range=[0, max_y2], showgrid=False, zeroline=False,
                    tickfont=dict(size=10), title_font=dict(size=10),
                    tickvals=np.linspace(0, max_y2, 5).tolist(),
                    ticktext=[_integer(v) for v in np.linspace(0, max_y2, 5)]),
        xaxis=dict(showgrid=False, linecolor="#B4C7DE",
                   tickfont=dict(size=9 if n > 4 else 10)),
    )
    return fig


# ============================================================
# 5. COMPLIANCE BY BUSINESS GROUP
# ============================================================

def _compliance_html(groups: pd.DataFrame) -> str:
    rows: list[str] = []
    for _, row in groups.iterrows():
        name = escape(_nice_label(row["business_group"]))
        valid = int(row["valid"])
        if valid:
            ok_pct = 100 * int(row["ok"]) / valid
            late_pct = 100 * int(row["late"]) / valid
            ok_label = _percent(ok_pct) if ok_pct >= 16 else ""
            late_label = _percent(late_pct) if late_pct >= 16 else ""
            track = (
                f'<div class="nes-biz-compliance-ok" style="width:{ok_pct:.5f}%" '
                f'title="{_integer(row["ok"])} offer ≤3 jam ({_percent(ok_pct)})">'
                f'{ok_label}</div>'
                f'<div class="nes-biz-compliance-late" style="width:{late_pct:.5f}%" '
                f'title="{_integer(row["late"])} offer >3 jam ({_percent(late_pct)})">'
                f'{late_label}</div>'
            )
        else:
            track = '<div class="nes-biz-compliance-ok" style="width:100%;background:#A7B7CA">N/A</div>'
        rows.append(
            '<div class="nes-biz-compliance-row">'
            f'<div class="nes-biz-compliance-label" title="{name}">{name}</div>'
            f'<div class="nes-biz-compliance-track">{track}</div></div>'
        )

    return (
        '<div class="nes-biz-card nes-biz-compliance-card">'
        + _heading("target", "NES Compliance by Business Group",
                   "Proporsi offer sesuai NES (≤3 jam) dan >3 jam")
        + '<div class="nes-biz-compliance-list">' + "".join(rows) + '</div>'
        + '<div class="nes-biz-legend">'
        + '<span><i style="background:#104E90"></i>Sesuai NES (≤3 jam)</span>'
        + '<span><i style="background:#E84A59"></i>>3 jam</span>'
        + '</div><div class="nes-biz-valid-note">Persentase dari offer dengan Entry Time valid</div></div>'
    )


# ============================================================
# 6. BUSINESS PERFORMANCE MATRIX (COB)
# ============================================================

def _matrix_figure(cobs: pd.DataFrame) -> go.Figure:
    """Matrix COB yang mudah dibaca pada kartu kecil.

    X = jumlah offer (otomatis memakai skala log bila rentang sangat lebar),
    Y = average Entry Time, ukuran bubble = jumlah offer >3 jam.
    Hanya maksimal tiga kategori penting diberi label; semua tetap ada di hover.
    """
    data = (
        cobs.loc[
            (cobs["valid"] > 0)
            & (cobs["offers"] > 0)
            & pd.to_numeric(cobs["avg"], errors="coerce").notna()
        ]
        .sort_values("offers", ascending=False)
        .copy()
    )
    fig = go.Figure()
    if data.empty:
        return fig

    volumes = data["offers"].astype(float)
    min_offer = float(volumes.min())
    max_offer = float(volumes.max())
    median_offer = float(volumes.median())
    max_avg = float(data["avg"].max())
    max_late = max(1, int(data["late"].max()))

    # COB kecil bisa hanya 8 offer, sementara COB terbesar >2.000 offer.
    # Pada sumbu linear, seluruh COB kecil bertumpuk di kiri. Skala log
    # menyebarkannya TANPA mengubah angka asli pada label sumbu/tooltip.
    use_log = max_offer / min_offer >= 20
    if use_log:
        x_min = max(0.1, min_offer / 1.65)
        x_max = max_offer * 1.48
        log_min, log_max = math.log10(x_min), math.log10(x_max)
        split = (math.log10(median_offer) - log_min) / (log_max - log_min)
    else:
        x_min = 0.0
        x_max = max_offer * 1.22
        split = median_offer / x_max

    split = min(1.0, max(0.0, split))
    y_max = max(4.5, max_avg + 1.10)
    target_y = NES_TARGET_HOURS / y_max

    # Warna kuadran menggunakan koordinat kertas [0,1], supaya tetap
    # BENAR saat x-axis memakai skala log (tanpa masalah transformasi shape).
    backgrounds = (
        (0, split, 0, target_y, "#F4F8FE"),
        (split, 1, 0, target_y, "#E8F2FF"),
        (0, split, target_y, 1, "#FFF9EC"),
        (split, 1, target_y, 1, "#FFF0F2"),
    )
    for x0, x1, y0, y1, color in backgrounds:
        fig.add_shape(
            type="rect", xref="paper", yref="paper",
            x0=x0, x1=x1, y0=y0, y1=y1,
            line_width=0, fillcolor=color, layer="below",
        )

    fig.add_shape(
        type="line", xref="paper", yref="paper",
        x0=0, x1=1, y0=target_y, y1=target_y,
        line=dict(color=RED, width=1.8, dash="dash"),
    )
    fig.add_shape(
        type="line", xref="paper", yref="paper",
        x0=split, x1=split, y0=0, y1=1,
        line=dict(color="#A8C4E3", width=1.4, dash="dash"),
    )

    # Bubble lebih kecil dan garis putih agar titik yang berdekatan
    # tetap dapat dibedakan. Tidak ada teks yang menumpuk di atas bubble.
    colors = []
    sizes = []
    for _, row in data.iterrows():
        high_avg = float(row["avg"]) > NES_TARGET_HOURS
        high_volume = float(row["offers"]) >= median_offer
        if high_avg and high_volume:
            colors.append(RED)
        elif high_avg:
            colors.append(AMBER)
        elif high_volume:
            colors.append(BLUE)
        else:
            colors.append(TEAL)
        sizes.append(9 + 12 * math.sqrt(max(0, int(row["late"])) / max_late))

    custom = [
        [str(row["cob"]), int(row["late"]), float(row["compliance"])]
        for _, row in data.iterrows()
    ]
    fig.add_trace(go.Scatter(
        x=data["offers"], y=data["avg"],
        mode="markers",
        marker=dict(
            size=sizes, color=colors, opacity=0.92,
            line=dict(color="#FFFFFF", width=1.5),
        ),
        customdata=custom,
        hovertemplate=(
            "<b>%{customdata[0]}</b>"
            "<br>Total Offer: %{x:,.0f}"
            "<br>Avg Entry Time: %{y:.2f} jam"
            "<br>Offer >3 jam: %{customdata[1]:,.0f}"
            "<br>Compliance: %{customdata[2]:.1f}%"
            "<extra></extra>"
        ),
        showlegend=False,
    ))

    # Maksimal tiga label penting; kategori lain dibaca lewat hover.
    # Label berbingkai putih dan leader line, sehingga tidak menyatu
    # dengan titik lain atau garis target NES.
    priority = data.loc[
        (data["avg"] > NES_TARGET_HOURS)
        & (data["offers"] >= median_offer)
    ]
    # Label: volume terbesar, durasi tertinggi, dan COB prioritas utama.
    # Jika tidak ada COB prioritas, pilih keterlambatan terbanyak.
    priority_row = (
        priority.sort_values("late", ascending=False).iloc[0]
        if not priority.empty
        else data.sort_values("late", ascending=False).iloc[0]
    )
    candidates = [
        data.sort_values("offers", ascending=False).iloc[0],
        data.sort_values("avg", ascending=False).iloc[0],
        priority_row,
    ]
    featured = []
    for row in candidates:
        if str(row["cob"]) not in [str(v["cob"]) for v in featured]:
            featured.append(row)

    def x_position(value: float) -> float:
        if use_log:
            return (math.log10(value) - math.log10(x_min)) / (math.log10(x_max) - math.log10(x_min))
        return (value - x_min) / (x_max - x_min)

    shown = []
    for row in featured:
        x = float(row["offers"])
        y = float(row["avg"])
        xn, yn = x_position(x), y / y_max
        # Hindari label ganda bila dua kategori hampir berada di titik sama.
        if any(abs(xn - xx) < 0.12 and abs(yn - yy) < 0.13 for xx, yy in shown):
            continue
        shown.append((xn, yn))
        # Di sisi kanan label digeser ke kiri; pada titik tinggi digeser
        # ke bawah; label tidak diletakkan tepat di atas garis target.
        if xn > 0.75:
            # Bubble besar di kanan: label di bawah-kiri, bukan pada
            # garis target maupun bubble kategori prioritas.
            ax, ay = -27, 24
        elif yn > 0.76:
            # Titik di bagian atas: label ditaruh di bawahnya.
            ax, ay = 18, 21
        else:
            ax, ay = 0, -23
        if abs(y - NES_TARGET_HOURS) < 0.40:
            ay = -24 if y >= NES_TARGET_HOURS else 24
        name = _nice_label(row["cob"])
        if len(name) > 15:
            name = name[:14] + "…"
        fig.add_annotation(
            # Plotly annotations on log axes expect log10(x),
            # while scatter traces themselves use the original offer counts.
            x=math.log10(x) if use_log else x,
            y=y, xref="x", yref="y",
            text=escape(name), showarrow=True,
            arrowhead=0, arrowsize=0.7, arrowwidth=1,
            arrowcolor="#8FAAC7", ax=ax, ay=ay,
            font=dict(size=9, color="#153B67"),
            bgcolor="rgba(255,255,255,0.94)",
            bordercolor="#DCE8F4", borderwidth=0.5, borderpad=2,
        )

    # Hanya satu penanda area, tidak menutupi area titik sebelah kiri.
    fig.add_annotation(
        xref="paper", yref="paper", x=0.97, y=0.97,
        text="Volume ≥ median · ET >3 jam", showarrow=False,
        xanchor="right", yanchor="top",
        font=dict(size=9, color="#B63C4B"),
        bgcolor="#FFE4E9", borderpad=3,
    )

    # Tick tetap menunjukkan JUMLAH OFFER asli, bukan log10(offer).
    if use_log:
        possible_ticks = []
        for power in range(-1, 8):
            for mult in (1, 2, 5):
                v = mult * 10 ** power
                if x_min <= v <= x_max:
                    possible_ticks.append(v)
        # Cukup 5–6 label agar angka tidak bertumpuk pada layar kecil.
        if len(possible_ticks) > 6:
            possible_ticks = possible_ticks[::2]
        xaxis = dict(
            type="log", range=[math.log10(x_min), math.log10(x_max)],
            tickmode="array", tickvals=possible_ticks,
            ticktext=[_integer(v) for v in possible_ticks],
        )
    else:
        xaxis = dict(type="linear", range=[x_min, x_max], tickformat=",.0f")

    fig.update_layout(
        height=231, template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=47, r=12, t=12, b=47),
        font=dict(family="Inter, Segoe UI, Arial", color=INK, size=10),
        dragmode=False,
        xaxis={
            **xaxis,
            "title": f"Volume Offer · median {_decimal(median_offer, 1)}" + (" (log)" if use_log else ""),
            "fixedrange": True, "showgrid": False,
            "linecolor": "#A8C2DC",
            "title_font": dict(size=10), "tickfont": dict(size=9),
            "automargin": True,
        },
        yaxis=dict(
            title="Avg Entry Time (jam) · target 3", range=[0, y_max],
            fixedrange=True, gridcolor="#DFEAF5", zeroline=False,
            title_font=dict(size=10), tickfont=dict(size=9),
            automargin=True,
        ),
        hoverlabel=dict(bgcolor="#103A6D", font=dict(color="white")),
        showlegend=False,
    )
    return fig


# ============================================================
# 7. TOP 10 COB / TOP 10 CLASS
# ============================================================

def _rank_html(data: pd.DataFrame, icon: str, title: str, subtitle: str,
               metric: str, label_field: str, red: bool = False) -> str:
    sorted_data = data.sort_values([metric, "offers"], ascending=False).head(10)
    if red:
        sorted_data = sorted_data.loc[sorted_data[metric] > 0]
    maximum = max(1, int(sorted_data[metric].max())) if not sorted_data.empty else 1
    rows: list[str] = []

    for _, row in sorted_data.iterrows():
        if label_field == "class_name":
            # CLASS selalu diidentifikasi bersama COB, agar kombinasi tetap benar.
            raw_label = (f'{row["cob"]} · {row["class_name"]}'
                         if str(row["cob"]) != str(row["class_name"])
                         else str(row["class_name"]))
        else:
            raw_label = str(row[label_field])
        label = escape(_nice_label(raw_label))
        count = int(row[metric])
        width = 100 * count / maximum
        rate = 100 * row["late"] / row["valid"] if row["valid"] else np.nan
        extra = escape(f'{raw_label} | Total Offer: {_integer(row["offers"])} | '
                       f'Offer valid: {_integer(row["valid"])} | Offer >3 jam: {_integer(row["late"])} | '
                       f'Persentase keterlambatan (dari valid): {_percent(rate)} | '
                       f'Avg Entry Time: {_decimal(row["avg"])} jam', quote=True)
        rows.append(
            f'<div class="nes-biz-rank-row" title="{extra}">'
            f'<span class="nes-biz-rank-name">{label}</span>'
            '<span class="nes-biz-rank-track">'
            f'<span class="nes-biz-rank-bar {"red" if red else ""}" '
            f'style="width:{width:.4f}%"></span>'
            f'<span class="nes-biz-rank-count">{_integer(count)}</span></span></div>'
        )

    if not rows or (red and int(sorted_data[metric].sum()) == 0):
        content = '<div class="nes-biz-no-data">Belum ada offer >3 jam pada filter ini.</div>' if red else '<div class="nes-biz-no-data">Belum ada data kategori.</div>'
    else:
        content = '<div class="nes-biz-rank-list">' + "".join(rows) + '</div>'

    return (
        '<div class="nes-biz-card nes-biz-rank-card">'
        + _heading(icon, title, subtitle) + content + '</div>'
    )


# ============================================================
# 8. INSIGHTS OTOMATIS DARI EXCEL
# ============================================================

def _insights_html(groups: pd.DataFrame, cobs: pd.DataFrame,
                   classes: pd.DataFrame, total_offers: int) -> str:
    if groups.empty:
        largest_text = "Belum ada Business Group untuk periode ini."
        best_text = "Belum ada grup dengan Entry Time valid."
    else:
        largest = groups.sort_values("offers", ascending=False).iloc[0]
        share = 100 * int(largest["offers"]) / max(1, total_offers)
        largest_text = (
            f'{_nice_label(largest["business_group"])} menyumbang '
            f'{_percent(share)} dari total offer ({_integer(largest["offers"])} offer). '
            f'Avg ET {_decimal(largest["avg"])} jam; compliance {_percent(largest["compliance"])}.'
        )

        valid = groups.loc[groups["valid"] > 0].copy()
        if valid.empty:
            best_text = "Belum ada Entry Time valid untuk menilai compliance."
        else:
            best = valid.sort_values(["compliance", "valid"],
                                    ascending=[False, False]).iloc[0]
            best_text = (
                f'{_nice_label(best["business_group"])} mencatat compliance tertinggi '
                f'{_percent(best["compliance"])} '
                f'({_integer(best["valid"])} offer valid), '
                f'Avg ET {_decimal(best["avg"])} jam (deskriptif).'
            )

    if groups.empty or int(groups["valid"].sum()) == 0:
        attention_text = "Belum ada Entry Time valid untuk menilai keterlambatan."
    elif classes.empty or int(classes["late"].sum()) == 0:
        attention_text = "Tidak ada offer >3 jam di antara offer dengan Entry Time valid."
    else:
        worst_cls = classes.sort_values(["late", "offers"], ascending=False).iloc[0]
        rate = 100 * worst_cls["late"] / worst_cls["valid"]
        attention_text = (
            f'{_nice_label(worst_cls["cob"])} · {_nice_label(worst_cls["class_name"])} '
            f'mencatat late terbanyak: {_integer(worst_cls["late"])} dari '
            f'{_integer(worst_cls["valid"])} offer valid ({_percent(rate)}). '
            'Jumlah late bukan peringkat tingkat keterlambatan.'
        )

    cards = (
        ("blue", "target", "Kontribusi Terbesar", largest_text),
        ("gold", "trend", "Kinerja Terbaik", best_text),
        ("pink", "warning", "Area Perhatian", attention_text),
    )
    body = "".join(
        f'<div class="nes-biz-insight {tone}">{_svg(icon)}'
        f'<div><strong>{escape(title)}</strong><span>{escape(text)}</span></div></div>'
        for tone, icon, title, text in cards
    )
    return (
        '<div class="nes-biz-card nes-biz-insights-card">'
        + _heading("bulb", "Business Insights",
                   "Temuan utama berdasarkan Business Group, COB, dan CLASS")
        + '<div class="nes-biz-insights-list">' + body + '</div></div>'
    )


# ============================================================
# 9. TABEL BUSINESS PERFORMANCE DETAIL
# ============================================================

def _business_table_data(detail: pd.DataFrame) -> pd.DataFrame:
    """Tabel summary per Business Group × COB × CLASS; numeric sort tetap benar."""
    rows = []
    for index, (_, row) in enumerate(detail.iterrows(), start=1):
        avg = row["avg"]
        status = ("—" if pd.isna(avg) else
                  "Sesuai" if float(avg) <= NES_TARGET_HOURS else "Tidak Sesuai")
        rows.append({
            "No": index,
            "Business Group": _nice_label(row["business_group"]),
            "COB": _nice_label(row["cob"]),
            "CLASS": _nice_label(row["class_name"]),
            "Total Offer": int(row["offers"]),
            "Avg Entry Time": float(avg) if pd.notna(avg) else None,
            "Offer ≤3 Jam": int(row["ok"]),
            "Offer >3 Jam": int(row["late"]),
            "Compliance Rate": float(row["compliance"]) if pd.notna(row["compliance"]) else None,
            "Status Avg Entry Time": status,
        })
    return pd.DataFrame(rows, columns=[
        "No", "Business Group", "COB", "CLASS", "Total Offer",
        "Avg Entry Time", "Offer ≤3 Jam", "Offer >3 Jam",
        "Compliance Rate", "Status Avg Entry Time",
    ])


# ============================================================
# TABEL INTERAKTIF — GAYA NAVY SEPERTI PAGE 4 (TANPA DEPENDENSI BARU)
# ============================================================

def _interactive_detail_html(
    table: pd.DataFrame,
    *,
    formats: dict[str, str],
    filter_columns: list[str],
    page_size: int = 6,
    min_table_width: int = 960,
) -> str:
    """Satu tabel interaktif: cari, filter, sort, halaman, gaya navy.

    Semua filter lokal hanya memengaruhi baris tabel. Sumber data tetap
    mengikuti filter global NES Dashboard. Data dimasukkan aman melalui JSON
    dan ditampilkan memakai textContent, bukan innerHTML.
    """
    columns = list(table.columns)
    specs = [{"name": col, "fmt": formats.get(col, "text")} for col in columns]
    numeric_formats = {"int", "hours", "delta", "pct"}
    rows = []
    for raw_row in table.itertuples(index=False, name=None):
        converted = []
        for col, value in zip(columns, raw_row):
            if pd.isna(value):
                converted.append(None)
            elif formats.get(col) in numeric_formats:
                number = float(value)
                converted.append(number if math.isfinite(number) else None)
            else:
                converted.append(str(value))
        rows.append(converted)

    def safe_json(obj: object) -> str:
        return json.dumps(obj, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")

    html_template = r'''<!doctype html>
<html lang="id"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<style>
*{box-sizing:border-box}html,body{margin:0;padding:0;background:transparent;
  color:#10284d;font-family:Inter,'Segoe UI',Arial,sans-serif;font-size:12px}
.toolbar{display:flex;align-items:center;flex-wrap:wrap;gap:7px;margin-bottom:9px}
.toolbar input,.toolbar select{height:32px;min-width:0;border:1px solid #C7D9EB;
  border-radius:7px;background:#fff;color:#17345D;padding:0 9px;outline:none;font-size:11px}
.toolbar input:focus,.toolbar select:focus{border-color:#0E64AD;box-shadow:0 0 0 2px #DCECFB}
.toolbar .search{flex:1 1 180px;min-width:150px}
.toolbar select{flex:0 1 136px;max-width:175px}
.toolbar button,.pager button{border:1px solid #C7D9EB;border-radius:7px;
  background:#F3F8FD;color:#0B4279;cursor:pointer;font-weight:750}
.toolbar button{height:32px;padding:0 12px;font-size:11px}
.toolbar button:hover,.pager button:not(:disabled):hover{background:#DDECFB}
.table-wrap{width:100%;overflow:auto;border:1px solid #C7D9EB;border-radius:8px;
  scrollbar-width:thin;max-height:285px}
table{width:100%;min-width:__MIN_WIDTH__px;border-collapse:separate;
  border-spacing:0;table-layout:auto}
thead th{position:sticky;top:0;z-index:2;background:linear-gradient(180deg,#145B9D,#0B315E);
  color:#fff;font-size:11px;font-weight:800;text-align:center;padding:10px 7px;
  white-space:nowrap;cursor:pointer;user-select:none;border-right:1px solid #608DB9}
thead th:last-child{border-right:0}thead th:hover{background:#1769AC}
thead th:focus-visible{outline:2px solid #FFB944;outline-offset:-3px}
.arrow{font-size:9px;margin-left:4px;color:#C8E6FF}
tbody td{padding:8px 7px;text-align:center;line-height:1.2;white-space:nowrap;
  max-width:240px;overflow:hidden;text-overflow:ellipsis;
  border-right:1px solid #D7E4F2;border-bottom:1px solid #D7E4F2;
  color:#15365E;font-size:11px;font-weight:600}
tbody td:last-child{border-right:0}
tbody tr:nth-child(even){background:#EDF5FE}
tbody tr:nth-child(odd){background:#FFF}
tbody tr:hover{background:#DDEDFC}
tbody tr:last-child td{border-bottom:0}
td.num{font-variant-numeric:tabular-nums;text-align:right;color:#123A68;font-weight:700}
td.seq{text-align:center;color:#58718E}
td.left{text-align:left}
.status{display:inline-block;padding:4px 9px;min-width:79px;border-radius:99px;
  font-size:10px;font-weight:800;line-height:1.15}
.status.ok{background:#DCF7E7;color:#08723C}
.status.bad{background:#FFE0E6;color:#B92840}
.status.na{background:#EDF2F8;color:#61778F}
.delta{font-weight:800;font-variant-numeric:tabular-nums}
.delta.good{color:#078647}.delta.bad{color:#CE3447}.delta.neutral{color:#4E6784}
.empty{text-align:center!important;color:#647C96;padding:20px!important}
.footer{display:flex;justify-content:space-between;align-items:center;
  gap:8px;flex-wrap:wrap;margin-top:9px;color:#58718E;font-size:11px}
.pager{display:flex;align-items:center;gap:7px}
.pager button{height:29px;padding:0 9px;font-size:11px}
.pager button:disabled{opacity:.4;cursor:default}
@media(max-width:720px){.toolbar .search{flex-basis:100%}
  .toolbar select{flex:1 1 120px;max-width:none}}
</style></head><body>
<div class="toolbar">
  <input id="search" class="search" type="search" placeholder="Cari data tabel..." aria-label="Cari data tabel"/>
  <span id="filters" style="display:contents"></span>
  <button id="reset" type="button">Reset</button>
</div>
<div class="table-wrap"><table aria-label="Tabel detail interaktif">
  <thead><tr id="head"></tr></thead><tbody id="body"></tbody>
</table></div>
<div class="footer"><span id="summary"></span></div>
<script>
'use strict';
const COLS=__COLS__;
const ROWS=__ROWS__;
const FILTERS=__FILTERS__;

const collator=new Intl.Collator('id',{numeric:true,sensitivity:'base'});
const fmtInt=new Intl.NumberFormat('id-ID',{maximumFractionDigits:0});
const fmtDec=new Intl.NumberFormat('id-ID',{minimumFractionDigits:2,maximumFractionDigits:2});
const fmtPct=new Intl.NumberFormat('id-ID',{minimumFractionDigits:1,maximumFractionDigits:1});
const byId=id=>document.getElementById(id);
const lower=value=>String(value??'').toLocaleLowerCase('id-ID');
const isNumeric=col=>['int','hours','delta','pct'].includes(COLS[col].fmt);
let sortCol=-1,sortDesc=false;
function display(value,col){
  if(value===null||value===undefined||value==='')return '—';
  const kind=COLS[col].fmt,number=Number(value);
  if(kind==='int')return fmtInt.format(number);
  if(kind==='hours')return fmtDec.format(number)+' jam';
  if(kind==='pct')return fmtPct.format(number)+'%';
  if(kind==='delta'){
    if(number>0)return '▲ +'+fmtDec.format(number)+' jam';
    if(number<0)return '▼ '+fmtDec.format(Math.abs(number))+' jam';
    return '→ 0,00 jam';
  }
  return String(value);
}
const filterControls=[];
for(const [index,colName] of FILTERS.entries()){
  const col=COLS.findIndex(c=>c.name===colName);
  if(col<0)continue;
  const select=document.createElement('select');select.id='filter'+index;
  select.setAttribute('aria-label','Filter '+colName);
  const all=document.createElement('option');all.value='';all.textContent='Semua '+colName;
  select.appendChild(all);
  const values=[...new Set(ROWS.map(r=>r[col]).filter(v=>v!==null&&String(v)!==''))];
  values.sort((a,b)=>collator.compare(String(a),String(b)));
  for(const value of values){const opt=document.createElement('option');
    opt.value=String(value);opt.textContent=String(value);select.appendChild(opt);}
  byId('filters').appendChild(select);
  filterControls.push({select,col});
  select.addEventListener('change',()=>{render();});
}
const head=byId('head');
COLS.forEach((column,i)=>{
  const th=document.createElement('th');th.tabIndex=0;
  th.setAttribute('role','button');th.setAttribute('aria-label','Urutkan '+column.name);
  const title=document.createElement('span');title.textContent=column.name;th.appendChild(title);
  const arrow=document.createElement('span');arrow.className='arrow';arrow.id='arrow'+i;
  th.appendChild(arrow);
  const change=()=>{if(sortCol===i){sortDesc=!sortDesc;}
    else{sortCol=i;sortDesc=isNumeric(i);}render();};
  th.addEventListener('click',change);
  th.addEventListener('keydown',event=>{
    if(event.key==='Enter'||event.key===' '){event.preventDefault();change();}});
  head.appendChild(th);
});
function selected(){
  const query=lower(byId('search').value.trim());
  const found=ROWS.map((values,index)=>({values,index})).filter(row=>{
    if(filterControls.some(f=>f.select.value&&String(row.values[f.col]??'')!==f.select.value))return false;
    return !query||row.values.some((value,i)=>
      lower(value).includes(query)||lower(display(value,i)).includes(query));
  });
  if(sortCol>=0){found.sort((a,b)=>{
    const va=a.values[sortCol],vb=b.values[sortCol];
    if(va===null&&vb===null)return a.index-b.index;
    if(va===null)return 1;if(vb===null)return -1;
    const comparison=isNumeric(sortCol)?Number(va)-Number(vb):collator.compare(String(va),String(vb));
    return (sortDesc?-comparison:comparison)||(a.index-b.index);
  });}
  return found;
}
function render(){
  const rows=selected(); const start=0, from=0, chunk=rows;
  const body=byId('body');body.replaceChildren();const fragment=document.createDocumentFragment();
  if(!chunk.length){const tr=document.createElement('tr');const td=document.createElement('td');
    td.colSpan=COLS.length;td.className='empty';td.textContent='Tidak ada data yang sesuai filter.';
    tr.appendChild(td);fragment.appendChild(tr);}
  for(const record of chunk){const tr=document.createElement('tr');
    record.values.forEach((value,i)=>{
      const td=document.createElement('td');const kind=COLS[i].fmt;
      if(isNumeric(i))td.classList.add('num');
      if(COLS[i].name==='No')td.classList.add('seq');
      if(['Business Group','COB','CLASS','Periode','Rentang Tanggal'].includes(COLS[i].name))td.classList.add('left');
      if(kind==='status'){
        const badge=document.createElement('span');badge.className='status '+
          (value==='Sesuai'?'ok':value==='Tidak Sesuai'?'bad':'na');
        badge.textContent=value==='Sesuai'?'✓ Sesuai':value==='Tidak Sesuai'?'! Tidak Sesuai':'—';
        td.appendChild(badge);
      }else if(kind==='delta'){
        const delta=document.createElement('span');
        delta.className='delta '+(value===null?'neutral':Number(value)<0?'good':Number(value)>0?'bad':'neutral');
        delta.textContent=display(value,i);td.appendChild(delta);
      }else{td.textContent=display(value,i);}
      td.title=display(value,i);tr.appendChild(td);
    });fragment.appendChild(tr);
  }
  body.appendChild(fragment);
 byId('summary').textContent=rows.length?
    `Menampilkan ${start+1}–${start+chunk.length} dari ${fmtInt.format(rows.length)} baris`:
    '0 baris ditemukan';
  COLS.forEach((_,i)=>{byId('arrow'+i).textContent=i===sortCol?(sortDesc?' ▼':' ▲'):' ⇅';});
}
byId('search').addEventListener('input',()=>{render();});
byId('reset').addEventListener('click',()=>{
  byId('search').value='';filterControls.forEach(f=>{f.select.value='';});
  sortCol=-1;sortDesc=false;render();
});
render();
</script></body></html>'''
    return (html_template.replace("__COLS__", safe_json(specs))
            .replace("__ROWS__", safe_json(rows))
            .replace("__FILTERS__", safe_json(filter_columns))
            .replace("__MIN_WIDTH__", str(int(min_table_width))))


# 10. RENDER — DIPANGGIL OLEH app.py: st.Page(business.render)
# ============================================================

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
    unknown = int(offers["business_group"].eq("Perlu Review").sum())
    if unknown: st.warning(f"{unknown} offer dengan klasifikasi bisnis belum terpetakan.")

    stats = summarize(offers)
    groups = _group_summary(offers)
    cobs = _prepare_summary(offers, ["cob"])
    classes = _prepare_summary(offers, ["cob", "class_name"])
    detail = _prepare_summary(offers, ["business_group", "cob", "class_name"])
    detail = detail.sort_values(
        ["offers", "late", "business_group", "cob", "class_name"],
        ascending=[False, False, True, True, True],
    ).reset_index(drop=True)
    deltas = _deltas(all_offers, offers, filters)

    # --- 4 KPI: sesuai JPG, angka dan pembanding dihitung otomatis. ---
    kpis = [
        ("layers", "Total Offer", _integer(stats["offers"]),
         "Seluruh offer sesuai filter", *deltas[0]),
        ("briefcase", "COB Aktif", str(_active_categories(offers, "cob")),
         "Jumlah kategori Class of Business", *deltas[1]),
        ("list", "CLASS Aktif", str(_active_categories(offers, "class_name")),
         "Jumlah kategori CLASS", *deltas[2]),
        ("shield", "NES Compliance", (f'{_decimal(stats["compliance"], 2)}%' if pd.notna(stats["compliance"]) else "—"),
         f'{_integer(stats["ok"])} dari {_integer(stats["valid"])} offer valid ≤3 jam',
         *deltas[3]),
    ]
    kpi_cols = st.columns(4, gap="small")
    for col, values in zip(kpi_cols, kpis):
        with col:
            st.markdown(_kpi(*values), unsafe_allow_html=True)

    # --- BARIS 1: Combo Chart | Compliance | Matrix ---
    combo_col, compliance_col, matrix_col = st.columns(
        [1.45, 1.0, 1.2], gap="small", vertical_alignment="top"
    )

    with combo_col:
        with st.container(key="nes_biz_combo_card"):
            st.markdown(
                _heading("bars", "Business Group Volume & Entry Time",
                         "Perbandingan jumlah offer dan rata-rata Entry Time per Business Group"),
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                _combo_figure(groups),
                key="nes_biz_combo_plot", width="stretch",
                config={"displaylogo": False, "displayModeBar": False,
                        "scrollZoom": True, "doubleClick": "reset"},
            )

    with compliance_col:
        st.markdown(_compliance_html(groups), unsafe_allow_html=True)

    with matrix_col:
        with st.container(key="nes_biz_matrix_card"):
            st.markdown(
                _heading("matrix", "Business Performance Matrix",
                         "Batas volume: median COB valid; target ET: 3 jam; ukuran titik: jumlah late"),
                unsafe_allow_html=True,
            )
            if cobs["valid"].sum() > 0:
                st.plotly_chart(
                    _matrix_figure(cobs),
                    key="nes_biz_matrix_plot", width="stretch",
                    config={"displaylogo": False, "displayModeBar": False,
                            "scrollZoom": False, "doubleClick": False},
                )
            else:
                st.markdown('<div class="nes-biz-no-data">Belum ada Entry Time valid.</div>',
                            unsafe_allow_html=True)

    # --- BARIS 2: Top 10 COB | Top 10 CLASS >3 Jam | Insights ---
    cob_col, class_col, insights_col = st.columns(
        [1.05, 1.05, 1.30], gap="small", vertical_alignment="top"
    )
    with cob_col:
        st.markdown(
            _rank_html(cobs, "list", "Top 10 COB by Offer Volume",
                       "10 COB dengan jumlah offer tertinggi", "offers", "cob"),
            unsafe_allow_html=True,
        )
    with class_col:
        st.markdown(
            _rank_html(classes, "layers", "Top 10 CLASS by Offer >3 Jam",
                       "10 kombinasi COB–CLASS dengan keterlambatan terbanyak",
                       "late", "class_name", red=True),
            unsafe_allow_html=True,
        )
    with insights_col:
        st.markdown(
            _insights_html(groups, cobs, classes, stats["offers"]),
            unsafe_allow_html=True,
        )

    # --- BARIS 3: Satu tabel interaktif seperti Page 4 (tanpa duplikasi). ---
    business_table = _business_table_data(detail)
    with st.container(key="nes_biz_table_card"):
        st.markdown(
            _heading("table", "Business Performance Detail",
                     "Kinerja per Business Group, COB, dan CLASS "
                     "(klik header untuk sort, cari atau filter)"),
            unsafe_allow_html=True,
        )
        components.html(
            _interactive_detail_html(
                business_table,
                formats={
                    "No": "int", "Total Offer": "int",
                    "Avg Entry Time": "hours", "Offer ≤3 Jam": "int",
                    "Offer >3 Jam": "int", "Compliance Rate": "pct",
                    "Status Avg Entry Time": "status",
                },
                filter_columns=["Business Group", "COB", "CLASS", "Status Avg Entry Time"],
                page_size=5,
                min_table_width=1160,
            ),
            height=365,
            scrolling=True,
        )
        st.download_button(
            "⬇ Unduh seluruh Business Performance Detail (CSV)",
            data=business_table.to_csv(index=False).encode("utf-8-sig"),
            file_name="NES_Business_Performance_Detail.csv",
            mime="text/csv",
            key="nes_biz_download",
        )
        st.markdown(
            '<div class="nes-biz-table-note">Status Avg Entry Time membandingkan rata-rata dengan target 3 jam, bukan kepatuhan semua offer. '
            'Compliance rate menggunakan offer dengan Entry Time valid. '
            'Filter pada tabel tidak mengubah KPI dan grafik.</div>',
            unsafe_allow_html=True,
        )
