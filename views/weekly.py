"""NES Dashboard — Page 2 / Weekly Performance.

Salin seluruh isi file ini ke views/weekly.py.
Header, navigasi tujuh halaman, dan filter global tetap milik app.py.
Seluruh angka dihitung dari data Excel yang dimuat oleh app.py.
"""

from __future__ import annotations

from html import escape
import json
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from nes.metrics import filter_offers, group_summary, month_name, weekly_summary
from nes.settings import GROUP_ORDER, NES_TARGET_HOURS
from nes.ui import empty_state

NAVY = "#104C8D"
DARK = "#0C2556"
TEAL = "#08A6A3"
RED = "#E84B58"

# 1. GAYA VISUAL KHUSUS PAGE 2 (TIDAK MENGUBAH PAGE LAIN)

PAGE_CSS = r""" <style>
.nes-title-bars, .nes-heading-bars {display:none !important;}
.nes-title::before, .nes-page-heading::before { content:""; display:block; flex:0 0 49px; width:49px; height:49px; background-size:contain; background-position:center; background-repeat:no-repeat; background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%230b5aa6' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Crect x='3' y='5' width='18' height='16' rx='2'/%3E%3Cpath d='M7 2v6M17 2v6M3 11h18M7 15h3M14 15h3M7 18h3'/%3E%3C/svg%3E"); }
.st-key-nes_wk_combo_card { background: #fff !important; border: 1px solid #bfd5ee !important; border-radius: 17px !important; box-shadow: 0 2px 5px #174b8321 !important; padding: 10px 16px 10px !important; height: 430px !important; overflow: hidden !important; }
.st-key-nes_wk_combo_card [data-testid="stVerticalBlock"] { gap: 0 !important; }
.st-key-nes_wk_combo_card [data-testid="stPlotlyChart"] { margin: 0 !important; padding: 0 !important; }
.st-key-nes_wk_combo_card [data-testid="stHorizontalBlock"] { align-items: center !important; }
.st-key-nes_wk_combo_card .stButton button { min-height: 34px !important; height: 34px !important; padding: 0 8px !important; background: linear-gradient(#fff, #e8f0fb) !important; border: 1px solid #c6d8ee !important; border-radius: 9px !important; color: #102c5d !important; box-shadow: 0 2px 3px #234b7820 !important; font-weight: 750 !important; font-size: 13px !important; }
.st-key-nes_wk_combo_card .stButton button:hover { background: #dceaff !important; border-color: #7baddc !important; }
.nes-wk-title { display: flex; align-items: flex-start; gap: 12px; min-width: 0; color: #0a2359; font-family: Inter, "Segoe UI", Arial, sans-serif; }
.nes-wk-title svg { width: 32px; height: 32px; flex: 0 0 32px; stroke: #0756a4; fill: none; stroke-width: 2.3; stroke-linecap: round; stroke-linejoin: round; }
.nes-wk-title strong { display: block; font-size: 19px; font-weight: 850; line-height: 1.15; letter-spacing: -.35px; }
.nes-wk-title small { display: block; font-size: 12px; font-weight: 500; color: #21365d; line-height: 1.28; margin-top: 2px; }
.nes-wk-card { box-sizing: border-box; background: #fff; border: 1px solid #bfd5ee; border-radius: 17px; box-shadow: 0 2px 5px #174b8321; padding: 10px 14px; overflow: hidden; font-family: Inter, "Segoe UI", Arial, sans-serif; }
.nes-wk-compliance-card {height: 229px;}
.nes-wk-group-card {height: 211px; margin-top: 0;}
.nes-wk-table-card {height: 271px;}
.nes-wk-insights-card {height: auto; min-height: 271px;}
.nes-wk-compliance-scroll { margin: 9px 3px 0 0; height: 143px; overflow-y: auto; overflow-x: hidden; scrollbar-color: #c0cee3 #f2f5fa; scrollbar-width: thin; }
.nes-wk-comp-row { display: grid; grid-template-columns: 75px minmax(0,1fr); align-items: center; gap: 9px; height: 23.5px; }
.nes-wk-comp-label { text-align: right; font-size: 12px; font-weight: 700; color: #152c56; white-space: nowrap; }
.nes-wk-comp-track { display: flex; width: 100%; height: 18px; overflow: hidden; border-radius: 4px; background: #e3ebf5; }
.nes-wk-comp-ok, .nes-wk-comp-late, .nes-wk-comp-missing { display: flex; align-items: center; justify-content: center; height: 100%; min-width: 0; color: #fff; font-size: 11px; font-weight: 800; white-space: nowrap; }
.nes-wk-comp-ok {background: #124e8f;}
.nes-wk-comp-late {background: #e94c5c;}
.nes-wk-comp-missing {background: #a9b8ca;}
.nes-wk-legend { display: flex; justify-content: center; align-items: center; gap: 23px; margin-top: 3px; color: #162d56; font-size: 11px; font-weight: 650; }
.nes-wk-swatch { display: inline-block; width: 11px; height: 11px; border-radius: 3px; margin-right: 5px; vertical-align: -1px; }
.nes-wk-group-body { position: relative; height: 101px; margin-top: 12px; }
.nes-wk-group-list { height: 100%; overflow-y: auto; scrollbar-width: thin; }
.nes-wk-group-row { display: grid; grid-template-columns: 107px minmax(0,1fr); gap: 9px; align-items: center; height: 24px; }
.nes-wk-group-name { font-size: 11px; font-weight: 750; color: #102751; text-align: right; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.nes-wk-group-track { position: relative; height: 16px; background: linear-gradient(to right, #e9f0f8 1px, transparent 1px); background-size: 25% 100%; }
.nes-wk-group-bar { position: absolute; left: 0; top: 2px; height: 12px; background: #13539b; border-radius: 2px; }
.nes-wk-group-value { position: absolute; top: 0; font-size: 11px; font-weight: 800; color: #122851; white-space: nowrap; }
.nes-wk-group-target { position: absolute; top: 0; bottom: 0; border-left: 2px dashed #e9434d; z-index: 2; pointer-events: none; }
.nes-wk-group-axis { display: flex; justify-content: space-between; margin-left: 116px; margin-top: 2px; color: #102751; font-size: 11px; font-weight: 700; }
.nes-wk-target-swatch {display:inline-block;width:24px;border-top:2px dashed #e9434d;margin-right:6px;vertical-align:middle;}
.nes-wk-table-scroll { margin-top: 10px; height: 199px; overflow: auto; border: 1px solid #c9d9ec; border-radius: 8px; scrollbar-width: thin; }
.nes-wk-table { width: 100%; min-width: 855px; border-collapse: separate; border-spacing: 0; color: #13254b; font-size: 11px; line-height: 1.25; }
.nes-wk-table thead th { position: sticky; top: 0; z-index: 3; height: 39px; background: linear-gradient(#165b9f, #0d396e); color: #fff; font-size: 11px; text-align: center; font-weight: 800; padding: 5px 5px; white-space: normal; border-right: 1px solid #8eafce; }
.nes-wk-table tbody td { text-align: center; padding: 5px 5px; height: 26px; border-right: 1px solid #d5e0ee; border-bottom: 1px solid #d5e0ee; white-space: nowrap; font-weight: 600; }
.nes-wk-table tbody tr:nth-child(even) td {background: #f0f6ff;}
.nes-wk-table tbody tr:nth-child(odd) td {background: #fff;}
.nes-wk-table tbody td:first-child {font-weight: 850;}
.nes-wk-table .nes-wk-delta-good {color: #078647; font-weight: 800;}
.nes-wk-table .nes-wk-delta-bad {color: #d72d3c; font-weight: 800;}
.nes-wk-table .nes-wk-status-ok {background: #dcf7e7 !important; color: #075d2d; font-weight: 800;}
.nes-wk-table .nes-wk-status-bad {background: #ffe2e8 !important; color: #b32434; font-weight: 800;}
.nes-wk-table .nes-wk-status-na {background: #eef2f7 !important; color: #5e718a;}
.nes-wk-insight-list {margin-top: 9px; display: grid; gap: 5px;}
.nes-wk-insight { box-sizing: border-box; min-height: 64px; display: flex; align-items: center; gap: 15px; border-radius: 12px; padding: 7px 14px; }
.nes-wk-insight.blue {background: #d8eaff;}
.nes-wk-insight.gold {background: #fff0c9;}
.nes-wk-insight.pink {background: #ffe1eb;}
.nes-wk-insight svg { flex: 0 0 39px; width: 39px; height: 39px; stroke: #092d67; stroke-width: 2.2; fill: none; stroke-linecap: round; stroke-linejoin: round; }
.nes-wk-insight.pink svg {stroke: #e22f3b;}
.nes-wk-insight strong { display: block; color: #102551; font-size: 13px; font-weight: 850; line-height: 1.18; }
.nes-wk-insight span { display: block; color: #1c3155; font-size: 11px; font-weight: 550; line-height: 1.24; margin-top: 2px; }
.nes-wk-months { display: flex; gap: 7px; margin: -2px 48px 0 78px; }
.nes-wk-month { box-sizing: border-box; text-align: center; background: #dae5f5; border-radius: 10px; color: #102750; padding: 5px 4px; font-size: 11px; font-weight: 800; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
@media (max-width: 1050px) { .nes-wk-title strong {font-size: 16px;}
.nes-wk-title small {font-size: 10px;}
.nes-wk-compliance-card {height: 229px;}
.nes-wk-group-row {grid-template-columns: 83px minmax(0,1fr);}
.nes-wk-group-axis {margin-left: 92px;}
.nes-wk-group-name {font-size: 10px;}
.nes-wk-table {min-width: 855px;}
}
@media (max-width: 740px) { .st-key-nes_wk_combo_card {height: auto !important; min-height: 420px;}
.nes-wk-compliance-card,.nes-wk-group-card, .nes-wk-table-card,.nes-wk-insights-card {height: auto; min-height: 210px;}
.nes-wk-insights-card {min-height: 265px;}
.nes-wk-months {margin-left: 45px; margin-right: 10px;}
}

/* Page 2: tabel interaktif tunggal seperti Page 4, tanpa tinggi kaku. */
.st-key-nes_wk_table_card {
  box-sizing:border-box!important;background:#fff!important;
  border:1px solid #BFD7F1!important;border-radius:16px!important;
  box-shadow:0 2px 5px #173F6920!important;
  padding:12px 14px!important;min-width:0!important;
  height:auto!important;overflow:visible!important;
}
.st-key-nes_wk_table_card [data-testid="stVerticalBlock"] {gap:.45rem!important;}
.st-key-nes_wk_table_card iframe {border:0!important;}
.st-key-nes_wk_table_card [data-testid="stDownloadButton"] button {
  min-height:33px!important;height:33px!important;
  background:#F1F7FF!important;color:#0B3971!important;
  border:1px solid #BFD7F1!important;border-radius:8px!important;
  font-size:12px!important;font-weight:750!important;
}
</style> """

# 2. FORMAT DAN IKON

def _int(value: object) -> str:
    return f"{int(value):,}".replace(",", ".")

def _dec(value: object, digits: int = 2) -> str:
    if pd.isna(value):
        return "—"
    return f"{float(value):.{digits}f}".replace(".", ",")

def _pct(value: object) -> str:
    return "—" if pd.isna(value) else f"{_dec(value, 1)}%"

def _label(row: pd.Series) -> str:
    """Misalnya: Des W4; tidak bergantung pada teks period."""
    return f"{month_name(str(row['month']), short=True).split()[0]} W{int(row['operational_week'])}"

ICONS = {
    "bars": '<path d="M4 20v-6h3v6M11 20V9h3v11M18 20V4h3v16"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "people": '<circle cx="9" cy="7" r="3"/><path d="M3 21v-3c0-3 3-5 6-5s6 2 6 5v3M16 4a3 3 0 0 1 0 6M17 13c3 0 5 2 5 5v3"/>',
    "table": '<rect x="2" y="3" width="20" height="18" rx="2"/><path d="M2 9h20M8 9v12M2 15h20"/>',
    "bulb": '<path d="M9 18h6M10 22h4M9 14a7 7 0 1 1 6 0c-1.2 1-1.5 2-1.5 4h-3c0-2-.3-3-1.5-4Z"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/>',
    "trend": '<path d="M3 17 9 11l4 4 8-9M15 6h6v6"/>',
    "warning": '<path d="m12 3 10 18H2L12 3Z"/><path d="M12 9v5M12 18h.01"/>',
}

def _svg(name: str) -> str:
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'

def _heading(icon: str, title: str, subtitle: str) -> str:
    return (
        '<div class="nes-wk-title">'
        + _svg(icon)
        + '<div><strong>' + escape(title) + '</strong>'
        + '<small>' + escape(subtitle) + '</small></div></div>'
    )

# 3. COMBINED CHART (ZOOM + / − / RESET, PAN, TOOLTIP)

def _zoom_in(total: int) -> None:
    current = int(st.session_state.get("nes_wk_visible", total))
    st.session_state["nes_wk_visible"] = max(3, current - max(1, current // 4))

def _zoom_out(total: int) -> None:
    current = int(st.session_state.get("nes_wk_visible", total))
    st.session_state["nes_wk_visible"] = min(total, current + max(1, current // 3))

def _zoom_reset(total: int) -> None:
    st.session_state["nes_wk_visible"] = total

def _combo_figure(weekly: pd.DataFrame, visible: int) -> go.Figure:
    n = len(weekly)
    x = list(range(n))
    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=x, y=weekly["offers"], name="Jumlah Offer", yaxis="y2",
        marker_color=NAVY, opacity=1,
        text=[_int(v) for v in weekly["offers"]],
        textposition="inside", insidetextanchor="middle",
        textfont=dict(color="white", size=11, family="Arial Black, Arial"),
        customdata=weekly["date_range"],
        hovertemplate="%{customdata}<br>Jumlah Offer: %{y:,.0f}<extra></extra>",
    ))

    fig.add_trace(go.Scatter(
        x=x, y=weekly["avg"], name="Avg Entry Time", mode="lines+markers+text",
        line=dict(color=TEAL, width=3),
        marker=dict(color="white", size=10, line=dict(color=TEAL, width=3)),
        text=[_dec(v) for v in weekly["avg"]],
        textposition="top center", textfont=dict(color=DARK, size=12),
        customdata=weekly["date_range"],
        hovertemplate="%{customdata}<br>Avg Entry Time: %{y:.2f} jam<extra></extra>",
        connectgaps=False,
    ))

    # Trace dummy untuk menampilkan legenda target merah.
    fig.add_trace(go.Scatter(
        x=[None], y=[None], name=f"Target NES: {_dec(NES_TARGET_HOURS, 0)} jam",
        mode="lines", line=dict(color=RED, dash="dash", width=2),
        hoverinfo="skip", showlegend=True,
    ))
    fig.add_hline(y=NES_TARGET_HOURS, line_color=RED, line_dash="dash", line_width=2,
                  annotation_text=f"Target NES: {_dec(NES_TARGET_HOURS, 0)} jam",
                  annotation_position="top right", annotation_font_color="#E02C39",
                  annotation_font_size=11)

    for i in range(1, n):
        if weekly.iloc[i]["month"] != weekly.iloc[i - 1]["month"]:
            fig.add_vline(x=i - 0.5, line_color="#7AA1CC", line_dash="dot", line_width=1.5)

    valid_avg = pd.to_numeric(weekly["avg"], errors="coerce").dropna()
    y_top = max(4.0, float(valid_avg.max()) * 1.24) if len(valid_avg) else 4.0
    offer_top = max(100.0, float(weekly["offers"].max()) * 1.30)
    y_top = math.ceil(y_top * 2) / 2
    offer_top = math.ceil(offer_top / 500) * 500

    fig.update_layout(
        height=319,
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=56, r=57, t=54, b=36),
        font=dict(family="Segoe UI, Arial, sans-serif", size=11, color=DARK),
        barmode="overlay", bargap=0.24, dragmode="pan",
        legend=dict(orientation="h", x=0.04, y=1.21, xanchor="left", yanchor="top",
                    font=dict(size=11, color=DARK), bgcolor="rgba(255,255,255,0)"),
        yaxis=dict(title="Avg Entry Time (jam)", range=[0, y_top],
                   gridcolor="#DDE8F5", zeroline=False,
                   tickfont=dict(size=10), title_font=dict(size=11)),
        yaxis2=dict(title="Jumlah Offer", overlaying="y", side="right",
                    range=[0, offer_top], showgrid=False, zeroline=False,
                    tickfont=dict(size=10), title_font=dict(size=11)),
        hoverlabel=dict(bgcolor="#0F3566", font=dict(color="white")),
    )
    fig.update_xaxes(
        tickmode="array", tickvals=x,
        ticktext=[f"W{int(w)}" for w in weekly["operational_week"]],
        range=[max(-0.5, n - visible - 0.5), n - 0.5],
        showgrid=False, linecolor="#AEC4DC", tickfont=dict(size=11),
        fixedrange=False,
    )
    return fig

def _month_bands(weekly: pd.DataFrame, visible: int) -> str:
    visible_df = weekly.tail(visible)
    counts = visible_df.groupby("month", sort=False).size()
    parts = []
    for month, count in counts.items():
        label = month_name(str(month))
        parts.append(
            f'<div class="nes-wk-month" style="flex:{int(count)}">{escape(label)}</div>'
        )
    return '<div class="nes-wk-months">' + "".join(parts) + '</div>'

# 4. WEEKLY NES COMPLIANCE — 6 BARIS TERLIHAT, SCROLL

def _compliance_html(weekly: pd.DataFrame) -> str:
    rows = []
    for _, row in weekly.iloc[::-1].iterrows():
        valid = int(row["valid"])
        label = escape(_label(row))
        if valid == 0:
            track = '<div class="nes-wk-comp-missing" style="width:100%">N/A</div>'
        else:
            ok_pct = 100 * int(row["ok"]) / valid
            late_pct = 100 * int(row["late"]) / valid
            ok_text = _pct(ok_pct) if ok_pct >= 12 else ""
            late_text = _pct(late_pct) if late_pct >= 12 else ""
            track = (
                f'<div class="nes-wk-comp-ok" style="width:{ok_pct:.5f}%" '
                f'title="{_int(row["ok"])} offer ≤3 jam ({_pct(ok_pct)})">{ok_text}</div>'
                f'<div class="nes-wk-comp-late" style="width:{late_pct:.5f}%" '
                f'title="{_int(row["late"])} offer >3 jam ({_pct(late_pct)})">{late_text}</div>'
            )
        rows.append(
            f'<div class="nes-wk-comp-row"><span class="nes-wk-comp-label">{label}</span>'
            f'<div class="nes-wk-comp-track">{track}</div></div>'
        )
    return (
        '<div class="nes-wk-card nes-wk-compliance-card">'
        + _heading("target", "Weekly NES Compliance", "Proporsi offer sesuai NES dan >3 jam per minggu")
        + '<div class="nes-wk-compliance-scroll">' + "".join(rows) + '</div>'
        + '<div class="nes-wk-legend">'
        + '<span><i class="nes-wk-swatch" style="background:#124e8f"></i>Sesuai NES (≤3 jam)</span>'
        + '<span><i class="nes-wk-swatch" style="background:#e94c5c"></i>>3 jam</span>'
        + '</div></div>'
    )

# 5. BUSINESS GROUP BREAKDOWN — NAVY, TARGET 3 JAM

def _group_html(offers: pd.DataFrame) -> str:
    groups = group_summary(offers)
    order = {name: i for i, name in enumerate(GROUP_ORDER)}
    if not groups.empty:
        groups = groups.assign(_order=groups["group"].map(lambda g: order.get(g, 99)))
        groups = groups.sort_values(["_order", "group"])

    valid_avg = pd.to_numeric(groups["avg"], errors="coerce").dropna()
    maximum = max(4.0, (float(valid_avg.max()) * 1.25) if len(valid_avg) else 4.0)
    maximum = math.ceil(maximum)
    target_x = 100 * NES_TARGET_HOURS / maximum
    rows = []

    for _, row in groups.iterrows():
        value = row["avg"]
        name = escape(str(row["group"]))
        pct = 0.0 if pd.isna(value) else max(0.0, min(100.0, 100 * float(value) / maximum))
        value_label = _dec(value)
        # Label dijaga agar tidak terpotong pada sisi kanan.
        label_left = min(pct + 1.3, 89.0)
        rows.append(
            '<div class="nes-wk-group-row">'
            f'<div class="nes-wk-group-name" title="{name}">{name}</div>'
            '<div class="nes-wk-group-track">'
            f'<span class="nes-wk-group-bar" style="width:{pct:.4f}%" '
            f'title="{name}: {value_label} jam"></span>'
            f'<span class="nes-wk-group-target" style="left:{target_x:.4f}%"></span>'
            f'<span class="nes-wk-group-value" style="left:{label_left:.4f}%">{value_label}</span>'
            '</div></div>'
        )
    if not rows:
        rows = ['<div style="padding:14px;color:#657c96">Belum ada data grup.</div>']

    ticks = "".join(f'<span>{_dec(i * maximum / 4, 1)}</span>' for i in range(5))
    return (
        '<div class="nes-wk-card nes-wk-group-card">'
        + _heading("people", "Business Group Breakdown", "Rata-rata Entry Time per Business Group")
        + '<div class="nes-wk-group-body">'
        + '<div class="nes-wk-group-list">'
        + '<div style="position:relative">'
        + "".join(rows) + '</div></div></div>'
        + f'<div class="nes-wk-group-axis">{ticks}</div>'
        + f'<div class="nes-wk-legend"><span><i class="nes-wk-target-swatch"></i>Target NES: {_dec(NES_TARGET_HOURS, 0)} jam</span></div>'
        + '</div>'
    )

# 6. TABEL WEEKLY PERFORMANCE SUMMARY

def _weekly_table_data(weekly: pd.DataFrame) -> pd.DataFrame:
    """Angka mentah untuk sorting numerik; tampilan diformat di iframe."""
    rows = []
    for _, row in weekly.iloc[::-1].iterrows():
        rows.append({
            "Periode": _label(row),
            "Rentang Tanggal": str(row["date_range"]),
            "Total Offer": int(row["offers"]),
            "Avg Entry Time": float(row["avg"]) if pd.notna(row["avg"]) else None,
            "Δ Avg Entry Time": float(row["delta_avg"]) if pd.notna(row["delta_avg"]) else None,
            "Offer ≤3 Jam": int(row["ok"]),
            "Offer >3 Jam": int(row["late"]),
            "Compliance Rate": float(row["compliance"]) if pd.notna(row["compliance"]) else None,
            "Status Avg Entry Time": str(row["status"]),
        })
    return pd.DataFrame(rows, columns=[
        "Periode", "Rentang Tanggal", "Total Offer", "Avg Entry Time",
        "Δ Avg Entry Time", "Offer ≤3 Jam", "Offer >3 Jam",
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
  const title=document.createElement('span');title.textContent=column.name;th.appendChild(title);if(column.name==='Status Avg Entry Time')th.title='Status berdasarkan rata-rata Entry Time terhadap target 3 jam, bukan kepatuhan seluruh offer.';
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


# 7. WEEKLY INSIGHTS — DATA DINAMIS, BUKAN ANGKA CONTOH JPG

def _insights_html(weekly: pd.DataFrame) -> str:
    valid = weekly.loc[weekly["valid"] > 0].sort_values(["month", "operational_week"]).copy()
    if valid.empty:
        summary = "Belum ada Entry Time valid untuk periode yang dipilih."
        trend = "Tren belum dapat dihitung tanpa data Entry Time valid."
        attention = "Periksa kelengkapan tanggal dan waktu entry pada file sumber."
    else:
        latest = valid.iloc[-1]
        latest_label = str(latest["period"])
        avg = float(latest["avg"])
        summary = (
            f"{latest_label}: rata-rata Entry Time {_dec(avg)} jam, "
            f"kepatuhan {_pct(latest['compliance'])}. "
            f"{_int(latest['late'])} dari {_int(latest['valid'])} offer dengan Entry Time valid melampaui NES."
        )
        if len(valid) < len(weekly):
            summary += " Ringkasan menggunakan minggu terakhir dengan data valid."
        peak = valid.loc[valid["avg"].idxmax()]
        if len(valid) > 1:
            trend = (
                f"Rata-rata tertinggi pada {peak['period']} ({_dec(peak['avg'])} jam); "
                f"minggu terakhir dengan data valid, {latest_label}, tercatat {_dec(avg)} jam."
            )
        else:
            trend = "Pilih beberapa minggu untuk membandingkan rata-rata Entry Time antarperiode."

        attention_weeks = valid.loc[valid["avg"] > NES_TARGET_HOURS]
        if not attention_weeks.empty:
            worst_avg = attention_weeks.loc[attention_weeks["avg"].idxmax()]
            attention = (
                f"{len(attention_weeks)} dari {len(valid)} minggu dengan data valid memiliki rata-rata "
                f"di atas target NES {_dec(NES_TARGET_HOURS, 0)} jam; tertinggi pada {worst_avg['period']}."
            )
        else:
            worst = valid.loc[valid["compliance"].idxmin()]
            attention = (
                f"Tidak ada rata-rata mingguan di atas target NES. Kepatuhan terendah pada "
                f"{worst['period']} ({_pct(worst['compliance'])}); {_int(worst['late'])} offer melampaui NES."
            )

    cards = [
        ("blue", "check", "Ringkasan Mingguan", summary),
        ("gold", "trend", "Tren dan Temuan Utama", trend),
        ("pink", "warning", "Area Perhatian", attention),
    ]
    body = "".join(
        f'<div class="nes-wk-insight {tone}">{_svg(icon)}'
        f'<div><strong>{escape(title)}</strong><span>{escape(text)}</span></div></div>'
        for tone, icon, title, text in cards
    )
    return (
        '<div class="nes-wk-card nes-wk-insights-card">'
        + _heading("bulb", "Weekly Insights", "Temuan otomatis berdasarkan filter aktif")
        + '<div class="nes-wk-insight-list">' + body + '</div></div>'
    )

# 8. RENDER HALAMAN — DIPANGGIL OLEH st.Page(weekly.render)

def render() -> None:
    st.markdown(PAGE_CSS, unsafe_allow_html=True)

    bundle = st.session_state.get("nes_bundle")
    if bundle is None:
        st.error("Data NES belum dimuat. Jalankan dashboard dari app.py.")
        return

    offers = filter_offers(bundle.offers, st.session_state.get("nes_filters"))
    if offers.empty:
        empty_state()
        return
    invalid = int((~offers["entry_valid"]).sum())
    if invalid: st.warning(f"{invalid} offer tanpa Entry Time valid; tidak masuk indikator durasi.")

    weekly = weekly_summary(offers)
    if weekly.empty:
        empty_state()
        return

    total = len(weekly)
    # Bila jumlah minggu berubah karena filter / Excel baru, batas zoom disesuaikan.
    current = int(st.session_state.get("nes_wk_visible", total))
    st.session_state["nes_wk_visible"] = max(1, min(total, current))

    # BARIS ATAS: 57% grafik kombinasi, 43% compliance + breakdown.
    left, right = st.columns([1.43, 1], gap="small", vertical_alignment="top")
    with left:
        with st.container(key="nes_wk_combo_card"):
            title_col, buttons_col = st.columns([0.75, 0.25], gap="small", vertical_alignment="center")
            with title_col:
                st.markdown(
                    _heading("bars", "Weekly Entry Time & Offer Volume",
                             "Jumlah penawaran dan rata-rata Entry Time per minggu operasional"),
                    unsafe_allow_html=True,
                )
            with buttons_col:
                plus, minus, reset = st.columns([1, 1, 1.65], gap="small")
                with plus:
                    st.button("+", key="nes_wk_zoom_in", help="Perbesar grafik",
                              on_click=_zoom_in, args=(total,), width="stretch",
                              disabled=total < 4)
                with minus:
                    st.button("−", key="nes_wk_zoom_out", help="Perkecil grafik",
                              on_click=_zoom_out, args=(total,), width="stretch")
                with reset:
                    st.button("↻ Reset", key="nes_wk_zoom_reset", help="Kembali ke semua minggu",
                              on_click=_zoom_reset, args=(total,), width="stretch")

            visible = int(st.session_state["nes_wk_visible"])
            st.plotly_chart(
                _combo_figure(weekly, visible),
                width="stretch",
                key="nes_wk_combined_plot",
                config={"displaylogo": False, "displayModeBar": False,
                        "scrollZoom": True, "doubleClick": "reset"},
            )
            st.markdown(_month_bands(weekly, visible), unsafe_allow_html=True)

    with right:
        st.markdown(_compliance_html(weekly), unsafe_allow_html=True)
        st.markdown(_group_html(offers), unsafe_allow_html=True)

    # BARIS BAWAH: tabel dan 3 insights pastel.
    table_col, insights_col = st.columns([1.43, 1], gap="small", vertical_alignment="top")
    with table_col:
        with st.container(key="nes_wk_table_card"):
            st.markdown(
                _heading("table", "Weekly Performance Summary",
                         "Volume, Entry Time, perubahan, dan kepatuhan mingguan "
                         "(klik header untuk sort, cari atau filter)"),
                unsafe_allow_html=True,
            )
            weekly_table = _weekly_table_data(weekly)
            components.html(
                _interactive_detail_html(
                    weekly_table,
                    formats={
                        "Total Offer": "int", "Avg Entry Time": "hours",
                        "Δ Avg Entry Time": "delta", "Offer ≤3 Jam": "int",
                        "Offer >3 Jam": "int", "Compliance Rate": "pct",
                        "Status Avg Entry Time": "status",
                    },
                    filter_columns=["Periode", "Status Avg Entry Time"],
                    page_size=5,
                    min_table_width=975,
                ),
                height=365,
                scrolling=True,
            )
            st.download_button(
                "⬇ Unduh seluruh Weekly Performance Summary (CSV)",
                data=weekly_table.to_csv(index=False).encode("utf-8-sig"),
                file_name="NES_Weekly_Performance_Summary.csv",
                mime="text/csv",
                key="nes_wk_download_summary",
            )
    with insights_col:
        st.markdown(_insights_html(weekly), unsafe_allow_html=True)
