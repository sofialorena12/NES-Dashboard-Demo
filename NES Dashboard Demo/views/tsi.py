"""NES Dashboard — Page 5 / TSI & Operational Performance.

INSTALASI
  Ganti file views/tsi.py dengan file ini; app.py sudah memanggil tsi.render().
  Header, navigasi, dan filter global tetap dikelola app.py.

SUMBER DATA
  st.session_state['nes_bundle'].offers, hasil pipeline Excel proyek NES.
  Filter global: st.session_state['nes_filters'].

KETENTUAN DATA
  - TSI wajib sudah dikonversi ke IDR oleh pipeline. TIDAK mengalikan kurs
    lagi dan TIDAK menggunakan angka TSI mentah sebagai IDR.
  - TSI kosong, <=0, non-finite, atau gagal konversi dikecualikan dari band.
  - Entry Time invalid tidak dimasukkan dalam rata-rata/compliance.
  - NES compliant: Entry Time <= NES_TARGET_HOURS (3 jam).
  - Band: (0,1 M], (1,10 M], (10,100 M], (100 M,1 T], >1 T.
  - Angka pada JPG desain adalah ilustrasi, bukan angka yang di-hardcode.

VISUAL
  Navy blue #104E90 untuk Offer Distribution, Average Entry Time, dan
  TSI Contribution. Deep Teal #176A70 untuk compliant, Red #E43C49
  untuk late. Tabel tunggal interaktif, header navy, filter, sort, cari,
  scrolling dan unduh CSV.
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

from nes.metrics import filter_offers, previous_period_comparison
from nes.settings import GROUP_ORDER, NES_TARGET_HOURS
from nes.ui import empty_state


# ---------------------------------------------------------------------------
# 1. DESIGN SYSTEM (hanya berlaku untuk Page 5)
# ---------------------------------------------------------------------------
NAVY = "#104E90"
NAVY_DARK = "#0B2D5E"
BLUE = "#10529A"        # Sama untuk tiga grafik TSI / Entry Time
TEAL = "#176A70"        # NES <= 3 jam
RED = "#E43C49"         # NES > 3 jam
INK = "#10254F"
GRID = "#E5ECF5"
TARGET = float(NES_TARGET_HOURS)

BANDS = (
    "≤ Rp1 M",
    "> Rp1–10 M",
    "> Rp10–100 M",
    "> Rp100 M–1 T",
    "> Rp1 T",
)
LIMITS = (1e9, 1e10, 1e11, 1e12)

# Jika nama kolom IDR berbeda di proyek lokal, isi dengan nama kolom itu.
# Biarkan None agar terdeteksi otomatis dari kandidat yang jelas dalam IDR.
TSI_VALUE_COLUMN: str | None = None
TSI_IDR_CANDIDATES = (
    "tsi_idr", "TSI_IDR", "tsi_value_idr", "total_si_idr",
    "total_sum_insured_idr", "tsi_converted_idr", "total_si_converted_idr",
)

PAGE_CSS = r"""
<style>
.nes-tsi-kpi,.nes-tsi-head,.nes-tsi-insights {font-family:Inter,'Segoe UI',Arial,sans-serif}
.nes-tsi-kpi {
  box-sizing:border-box;min-height:108px;background:#fff;border:1px solid #BFD7F1;
  border-radius:14px;box-shadow:0 2px 5px #173F691C;padding:12px 13px;
  display:flex;align-items:center;gap:11px;min-width:0;
}
.nes-tsi-kpi-icon {
  width:52px;height:52px;flex:0 0 52px;border-radius:50%;background:#E6F2FF;
  color:#0758A4;display:flex;align-items:center;justify-content:center;
}
.nes-tsi-kpi-icon svg {width:30px;height:30px;fill:none;stroke:currentColor;
  stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}
.nes-tsi-kpi-body {min-width:0;flex:1}
.nes-tsi-kpi-label {color:#0A2257;font-size:13px;font-weight:850;line-height:1.18}
.nes-tsi-kpi-value {color:#081C52;font-size:28px;font-weight:850;line-height:1.14;
  margin-top:3px;letter-spacing:-.5px;white-space:nowrap}
.nes-tsi-kpi-sub {color:#37516F;font-size:10px;font-weight:600;line-height:1.3;
  margin-top:3px;overflow-wrap:anywhere}
.nes-tsi-delta {flex:0 0 81px;max-width:81px;box-sizing:border-box;
  min-height:57px;background:#EDF3FA;color:#416281;border-radius:9px;
  padding:7px 4px;text-align:center;display:flex;flex-direction:column;justify-content:center}
.nes-tsi-delta.good {background:#E5F7EC;color:#087846}
.nes-tsi-delta.bad {background:#FFE7EA;color:#C92F42}
.nes-tsi-delta strong {font-size:12px;font-weight:850;line-height:1.1}
.nes-tsi-delta small {font-size:9px;color:#3C5670;font-weight:650;line-height:1.2;margin-top:4px}
.nes-tsi-head {display:flex;align-items:flex-start;gap:9px;color:#091F56;min-width:0}
.nes-tsi-head svg {width:23px;height:23px;flex:0 0 23px;stroke:#0757A5;
  stroke-width:2.2;fill:none;stroke-linecap:round;stroke-linejoin:round}
.nes-tsi-head strong {display:block;font-size:15px;font-weight:850;line-height:1.18}
.nes-tsi-head small {display:block;font-size:10.5px;color:#385474;
  font-weight:600;line-height:1.25;margin-top:3px}
.st-key-nes_tsi_distribution_card,.st-key-nes_tsi_entry_card,
.st-key-nes_tsi_compliance_card,.st-key-nes_tsi_contribution_card,
.st-key-nes_tsi_detail_card {
  box-sizing:border-box!important;background:#fff!important;
  border:1px solid #BFD7F1!important;border-radius:14px!important;
  box-shadow:0 2px 5px #173F691C!important;padding:12px 14px!important;
  height:auto!important;overflow:visible!important;min-width:0!important;
}
.st-key-nes_tsi_distribution_card,.st-key-nes_tsi_entry_card,
.st-key-nes_tsi_compliance_card,.st-key-nes_tsi_contribution_card {
  min-height:346px!important;
}
.st-key-nes_tsi_detail_card {min-height:450px!important}
.st-key-nes_tsi_distribution_card [data-testid='stVerticalBlock'],
.st-key-nes_tsi_entry_card [data-testid='stVerticalBlock'],
.st-key-nes_tsi_compliance_card [data-testid='stVerticalBlock'],
.st-key-nes_tsi_contribution_card [data-testid='stVerticalBlock'],
.st-key-nes_tsi_detail_card [data-testid='stVerticalBlock'] {gap:.45rem!important}
.st-key-nes_tsi_distribution_card [data-testid='stPlotlyChart'],
.st-key-nes_tsi_entry_card [data-testid='stPlotlyChart'],
.st-key-nes_tsi_compliance_card [data-testid='stPlotlyChart'],
.st-key-nes_tsi_contribution_card [data-testid='stPlotlyChart'] {margin:0!important;padding:0!important}
.st-key-nes_tsi_detail_card iframe {border:0!important}
.st-key-nes_tsi_detail_card [data-testid='stDownloadButton'] button {
  background:#F0F7FF!important;color:#0B3971!important;border:1px solid #BFD7F1!important;
  border-radius:8px!important;min-height:33px!important;height:33px!important;
  font-size:12px!important;font-weight:750!important;
}
.nes-tsi-insights {box-sizing:border-box;min-height:450px;background:#fff;
  border:1px solid #BFD7F1;border-radius:14px;box-shadow:0 2px 5px #173F691C;
  padding:12px 14px}
.nes-tsi-insights-list {display:grid;gap:11px;margin-top:14px}
.nes-tsi-insight {box-sizing:border-box;min-height:108px;border-radius:10px;
  display:flex;gap:11px;align-items:center;padding:12px 13px}
.nes-tsi-insight.blue {background:#DCEBFF}
.nes-tsi-insight.yellow {background:#FFF0C9}
.nes-tsi-insight.pink {background:#FFE2E9}
.nes-tsi-insight svg {width:28px;height:28px;flex:0 0 28px;stroke:#0A3B7B;
  fill:none;stroke-width:2.1;stroke-linecap:round;stroke-linejoin:round}
.nes-tsi-insight.pink svg {stroke:#D92F43}
.nes-tsi-insight strong {font-size:13px;font-weight:850;color:#0A2555;line-height:1.2}
.nes-tsi-insight span {display:block;color:#233A5B;font-size:11px;
  line-height:1.38;font-weight:600;margin-top:4px}
.nes-tsi-note {font-size:10px;color:#4C6886;line-height:1.35}
@media(max-width:1380px){
  .nes-tsi-kpi {padding:9px;gap:7px;min-height:100px}
  .nes-tsi-kpi-icon {width:43px;height:43px;flex-basis:43px}
  .nes-tsi-kpi-icon svg {width:26px;height:26px}
  .nes-tsi-kpi-label {font-size:11.5px}
  .nes-tsi-kpi-value {font-size:24px}
  .nes-tsi-kpi-sub {font-size:9px}
  .nes-tsi-delta {flex-basis:67px;max-width:67px}
  .nes-tsi-delta strong {font-size:10.5px}
  .nes-tsi-head strong {font-size:13.5px}
  .nes-tsi-head small {font-size:9.5px}
}
@media(max-width:700px){
  .nes-tsi-insights {min-height:0}
  .nes-tsi-insight {min-height:84px}
}
</style>
"""

ICONS = {
    "layers": '<path d="m12 2 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 17l9 5 9-5"/>',
    "bars": '<path d="M4 20v-6h3v6M11 20V9h3v11M18 20V4h3v16"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/>',
    "shield": '<path d="M12 2 21 6v6c0 5-3.5 8.3-9 10-5.5-1.7-9-5-9-10V6z"/><path d="m8 12 3 3 5-6"/>',
    "table": '<rect x="2" y="3" width="20" height="18" rx="2"/><path d="M2 9h20M8 9v12M2 15h20"/>',
    "bulb": '<path d="M9 18h6M10 22h4M9 14a7 7 0 1 1 6 0c-1.2 1-1.5 2-1.5 4h-3c0-2-.3-3-1.5-4Z"/>',
    "warning": '<path d="M12 3 22 21H2L12 3Z"/><path d="M12 9v5M12 18h.01"/>',
}


def _svg(name: str) -> str:
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def _heading(icon: str, title: str, subtitle: str) -> str:
    return ('<div class="nes-tsi-head">' + _svg(icon) + '<div><strong>'
            + escape(title) + '</strong><small>' + escape(subtitle)
            + '</small></div></div>')


def _count(value: int | float) -> str:
    return f"{int(value):,}".replace(",", ".")


def _decimal(value: float, digits: int = 2) -> str:
    if not np.isfinite(value):
        return "—"
    return f"{value:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _percent(value: float) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return _decimal(number, 2) + "%" if np.isfinite(number) else "—"


def _money(value: float, *, compact: bool = True) -> str:
    if not np.isfinite(value):
        return "—"
    if not compact:
        return "Rp " + _count(round(value))
    v = abs(float(value))
    if v >= 1e12:
        return "Rp " + _decimal(value / 1e12) + " T"
    if v >= 1e9:
        return "Rp " + _decimal(value / 1e9) + " M"
    if v >= 1e6:
        return "Rp " + _decimal(value / 1e6) + " Jt"
    return "Rp " + _count(round(value))


def _nice(value: object) -> str:
    if value is None or pd.isna(value):
        return "TIDAK DIKETAHUI"
    value = str(value).strip()
    return value if value and value.lower() not in {"nan", "none", "null"} else "TIDAK DIKETAHUI"


def _bool_series(series: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(series):
        return series.fillna(False).astype(bool)
    return series.astype("string").str.strip().str.lower().isin(("true", "1", "yes", "ya"))


def _tsi_column(offers: pd.DataFrame) -> str:
    if TSI_VALUE_COLUMN:
        if TSI_VALUE_COLUMN not in offers.columns:
            raise ValueError(f"Kolom TSI yang dikonfigurasi tidak ditemukan: {TSI_VALUE_COLUMN}")
        return TSI_VALUE_COLUMN
    for col in TSI_IDR_CANDIDATES:
        if col in offers.columns:
            return col
    # Di pipeline NES lama, total_si adalah hasil perkalian kurs dan memiliki
    # flag tsi_conversion_valid. Tanpa flag, total_si mungkin masih TSI mentah.
    if "total_si" in offers.columns and "tsi_conversion_valid" in offers.columns:
        return "total_si"
    raise ValueError(
        "Tidak ditemukan kolom TSI yang sudah dikonversi ke IDR. "
        "Periksa nes/data_pipeline.py, lalu sesuaikan TSI_VALUE_COLUMN "
        "di bagian awal views/tsi.py. Jangan menggunakan TSI mentah sebagai IDR."
    )


# ---------------------------------------------------------------------------
# 2. PENGOLAHAN DATA — SELALU DARI EXCEL YANG SUDAH DIMUAT APP
# ---------------------------------------------------------------------------

def _prepare(offers: pd.DataFrame) -> pd.DataFrame:
    required = {"entry_time_hours", "entry_valid", "business_group"}
    missing = sorted(required - set(offers.columns))
    if missing:
        raise ValueError("Kolom pipeline NES tidak tersedia: " + ", ".join(missing))
    frame = offers.copy()
    col = _tsi_column(frame)
    tsi = pd.to_numeric(frame[col], errors="coerce")
    tsi_valid = tsi.notna() & np.isfinite(tsi) & tsi.gt(0)
    # Pertahankan status audit konversi yang disediakan pipeline jika ada.
    for flag in ("tsi_conversion_valid", "tsi_valid", "tsi_idr_valid"):
        if flag in frame.columns:
            tsi_valid = tsi_valid & _bool_series(frame[flag])
    frame["_tsi_idr"] = tsi.where(tsi_valid)
    frame["_tsi_valid"] = tsi_valid

    hours = pd.to_numeric(frame["entry_time_hours"], errors="coerce")
    entry_valid = (_bool_series(frame["entry_valid"]) & hours.notna()
                   & np.isfinite(hours) & hours.ge(0))
    frame["_hours"] = hours.where(entry_valid)
    frame["_entry_valid"] = entry_valid
    frame["_joint_valid"] = tsi_valid & entry_valid
    frame["_compliant"] = frame["_joint_valid"] & hours.le(TARGET)
    frame["_late"] = frame["_joint_valid"] & hours.gt(TARGET)

    frame["_band"] = pd.Series(pd.NA, index=frame.index, dtype="string")
    # pd.cut: (0, 1 M], (1 M, 10 M], dst; tepat di batas masuk band bawah.
    cut = pd.cut(tsi.where(tsi_valid), bins=[0, *LIMITS, np.inf],
                 labels=list(BANDS), include_lowest=False, right=True)
    frame.loc[tsi_valid, "_band"] = cut.loc[tsi_valid].astype("string")
    frame["business_group"] = frame["business_group"].map(_nice)
    return frame


def _stats(frame: pd.DataFrame) -> dict:
    tsi_rows = frame.loc[frame["_tsi_valid"]]
    joint = frame.loc[frame["_joint_valid"]]
    return {
        "total": float(tsi_rows["_tsi_idr"].sum()) if len(tsi_rows) else 0.0,
        "average": float(tsi_rows["_tsi_idr"].mean()) if len(tsi_rows) else np.nan,
        "avg_hours": float(joint["_hours"].mean()) if len(joint) else np.nan,
        "compliance": float(joint["_compliant"].mean() * 100) if len(joint) else np.nan,
        "tsi_count": int(len(tsi_rows)),
        "joint_count": int(len(joint)),
        "compliant_count": int(joint["_compliant"].sum()),
        "late_count": int(joint["_late"].sum()),
        "excluded_tsi": int((~frame["_tsi_valid"]).sum()),
        "excluded_entry": int((frame["_tsi_valid"] & ~frame["_entry_valid"]).sum()),
    }


def _previous_stats(all_offers: pd.DataFrame, filters: dict) -> dict | None:
    try:
        comparison = previous_period_comparison(all_offers, filters)
        if not comparison or not comparison.get("months"):
            return None
        previous = filter_offers(all_offers, {**filters, "months": comparison["months"]})
        if previous.empty:
            return None
        old = _stats(_prepare(previous))
        return old if old["tsi_count"] else None
    except (KeyError, ValueError, TypeError):
        return None


def _delta(now: float, old: float | None, *, kind: str,
           higher_better: bool) -> tuple[str, str]:
    if old is None or not np.isfinite(now) or not np.isfinite(old):
        return "—", "neutral"
    diff = float(now) - float(old)
    if kind == "pp":
        label = _decimal(abs(diff), 1) + " p.p."
    elif kind == "hours":
        label = _decimal(abs(diff), 2) + " jam"
    elif old == 0:
        label = "—" if diff != 0 else "0,0%"
    else:
        label = _percent(abs(diff / old) * 100)
    arrow = "↑" if diff > 1e-9 else "↓" if diff < -1e-9 else "→"
    tone = ("neutral" if abs(diff) <= 1e-9 else
            "good" if (diff > 0) == higher_better else "bad")
    return arrow + " " + label, tone


def _kpi(icon: str, label: str, value: str, subtitle: str,
         delta: tuple[str, str]) -> str:
    d, tone = delta
    caption = "vs. periode sebelumnya" if d != "—" else "pembanding tidak tersedia"
    return ('<div class="nes-tsi-kpi"><div class="nes-tsi-kpi-icon">'
            + _svg(icon) + '</div><div class="nes-tsi-kpi-body">'
            + f'<div class="nes-tsi-kpi-label">{escape(label)}</div>'
            + f'<div class="nes-tsi-kpi-value">{escape(value)}</div>'
            + f'<div class="nes-tsi-kpi-sub">{escape(subtitle)}</div></div>'
            + f'<div class="nes-tsi-delta {tone}"><strong>{escape(d)}</strong>'
            + f'<small>{escape(caption)}</small></div></div>')


def _band_summary(frame: pd.DataFrame) -> pd.DataFrame:
    tsi_rows = frame.loc[frame["_tsi_valid"]].copy()
    rows = []
    for band in BANDS:
        part = tsi_rows.loc[tsi_rows["_band"] == band]
        joint = part.loc[part["_joint_valid"]]
        rows.append({
            "band": band, "offers": int(len(part)),
            "total_tsi": float(part["_tsi_idr"].sum()) if len(part) else 0.0,
            "avg_tsi": float(part["_tsi_idr"].mean()) if len(part) else np.nan,
            "avg_hours": float(joint["_hours"].mean()) if len(joint) else np.nan,
            "entry_count": int(len(joint)),
            "compliant": int(joint["_compliant"].sum()),
            "late": int(joint["_late"].sum()),
            "compliance": (float(joint["_compliant"].mean() * 100)
                           if len(joint) else np.nan),
        })
    return pd.DataFrame(rows)


def _group_summary(frame: pd.DataFrame) -> pd.DataFrame:
    tsi_rows = frame.loc[frame["_tsi_valid"]]
    if tsi_rows.empty:
        return pd.DataFrame(columns=["business_group", "offers", "total_tsi"])
    result = tsi_rows.groupby("business_group", dropna=False, observed=True).agg(
        offers=("_tsi_idr", "size"), total_tsi=("_tsi_idr", "sum")
    ).reset_index()
    order = {g: i for i, g in enumerate(GROUP_ORDER)}
    result["_order"] = result["business_group"].map(order).fillna(999)
    return result.sort_values(["_order", "business_group"]).drop(columns="_order")


def _detail(frame: pd.DataFrame) -> pd.DataFrame:
    tsi_rows = frame.loc[frame["_tsi_valid"]].copy()
    cols = ["TSI Band", "Business Group", "Total Offer", "Total TSI (IDR)",
            "Avg TSI (IDR)", "Avg Entry Time (jam)", "Offer >3 Jam",
            "NES Compliance", "Offer Entry Valid"]
    if tsi_rows.empty:
        return pd.DataFrame(columns=["No", *cols])
    records = []
    for (band, group), part in tsi_rows.groupby(["_band", "business_group"],
                                                  dropna=False, observed=True):
        joint = part.loc[part["_joint_valid"]]
        records.append({
            "TSI Band": str(band), "Business Group": str(group),
            "Total Offer": int(len(part)),
            "Total TSI (IDR)": float(part["_tsi_idr"].sum()),
            "Avg TSI (IDR)": float(part["_tsi_idr"].mean()),
            "Avg Entry Time (jam)": float(joint["_hours"].mean()) if len(joint) else np.nan,
            "Offer >3 Jam": int(joint["_late"].sum()),
            "NES Compliance": float(joint["_compliant"].mean() * 100) if len(joint) else np.nan,
            "Offer Entry Valid": int(len(joint)),
        })
    result = pd.DataFrame(records)
    result["_band_order"] = result["TSI Band"].map({b: i for i, b in enumerate(BANDS)})
    result["_group_order"] = result["Business Group"].map(
        {g: i for i, g in enumerate(GROUP_ORDER)}).fillna(999)
    result = result.sort_values(["_band_order", "_group_order", "Business Group"])
    result = result.drop(columns=["_band_order", "_group_order"]).reset_index(drop=True)
    result.insert(0, "No", np.arange(1, len(result) + 1))
    return result[["No", *cols]]


# ---------------------------------------------------------------------------
# 3. PLOTLY — HOVER INTERAKTIF, NILAI DINAMIS
# ---------------------------------------------------------------------------

def _chart_base(fig: go.Figure, height: int = 266, *,
                margin: dict | None = None) -> go.Figure:
    fig.update_layout(
        template="plotly_white", height=height,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, Arial", size=11, color=INK),
        margin=margin or dict(l=100, r=36, t=15, b=38),
        hoverlabel=dict(bgcolor="#123C72", font=dict(color="#FFFFFF", size=11)),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, tickfont=dict(size=10))
    fig.update_yaxes(showgrid=False, tickfont=dict(size=10))
    return fig


def _empty_chart(message: str = "Belum ada data valid pada filter ini") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=escape(message), x=.5, y=.5, xref="paper", yref="paper",
                       showarrow=False, font=dict(color="#56718F", size=12))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _chart_base(fig, 266, margin=dict(l=10, r=10, t=5, b=5))


def _distribution_figure(summary: pd.DataFrame) -> go.Figure:
    total = int(summary["offers"].sum())
    if not total:
        return _empty_chart()
    data = summary.iloc[::-1]
    pct = data["offers"].to_numpy() / total * 100
    fig = go.Figure(go.Bar(
        x=data["offers"], y=data["band"], orientation="h", marker_color=BLUE,
        text=[f"{_count(n)}" if n else ""
              for n, p in zip(data["offers"], pct)],
        textposition="outside", textfont=dict(color=INK, size=11),
        customdata=[[int(n), _percent(float(p))] for n, p in zip(data["offers"], pct)],
        hovertemplate=("<b>%{y}</b><br>Jumlah offer: %{customdata[0]:,}"
                       "<br>Proporsi: %{customdata[1]}<extra></extra>"),
        cliponaxis=False,
    ))
    fig.update_layout(showlegend=False, bargap=.33)
    fig.update_xaxes(title="Jumlah Offer", rangemode="tozero",
                     range=[0, max(summary["offers"].max() * 1.22, 1)],
                     title_font=dict(size=10), fixedrange=True)
    fig.update_yaxes(type="category", fixedrange=True)
    return _chart_base(fig, 270, margin=dict(l=104, r=22, t=10, b=40))


def _entry_figure(summary: pd.DataFrame) -> go.Figure:
    data = summary.loc[summary["entry_count"] > 0]
    if data.empty:
        return _empty_chart("Belum ada Entry Time valid untuk TSI ini")
    max_y = max(float(data["avg_hours"].max()), TARGET, .1)
    fig = go.Figure(go.Bar(
        x=data["band"], y=data["avg_hours"], marker_color=BLUE,
        text=[_decimal(v) + " jam" for v in data["avg_hours"]],
        textposition="outside", textfont=dict(size=11, color=INK),
        customdata=[[int(n), _percent(float(c)) if np.isfinite(c) else "—"]
                    for n, c in zip(data["entry_count"], data["compliance"])],
        hovertemplate=("<b>%{x}</b><br>Rata-rata Entry Time: %{y:.2f} jam"
                       "<br>Offer Entry Time valid: %{customdata[0]}"
                       "<br>NES Compliance: %{customdata[1]}<extra></extra>"),
        cliponaxis=False,
    ))
    fig.add_hline(y=TARGET, line_dash="dash", line_color=RED, line_width=1.7,
                  )
    fig.add_trace(go.Scatter(x=list(data["band"]), y=[TARGET]*len(data), mode="lines", line=dict(color=RED,dash="dash"), name="Target NES: 3 jam", hoverinfo="skip"))
    fig.data[0].showlegend=False
    fig.update_layout(showlegend=True, bargap=.26)
    fig.update_xaxes(type="category", categoryorder="array",
                     categoryarray=list(BANDS), tickfont=dict(size=9), fixedrange=True)
    fig.update_yaxes(title="Entry Time (jam)", range=[0, max_y * 1.26],
                     title_font=dict(size=10), fixedrange=True)
    return _chart_base(fig, 270, margin=dict(l=49, r=20, t=27, b=57))


def _compliance_figure(summary: pd.DataFrame) -> go.Figure:
    data = summary.loc[summary["entry_count"] > 0].iloc[::-1]
    if data.empty:
        return _empty_chart("Belum ada Entry Time valid per TSI Band")
    fig = go.Figure()
    for label, count_col, color in (("≤3 jam (Compliant)", "compliant", "#245A96"),
                                     (">3 jam (Late)", "late", "#D5545A")):
        pct = data[count_col].to_numpy() / data["entry_count"].to_numpy() * 100
        fig.add_trace(go.Bar(
            x=pct, y=data["band"], orientation="h", name=label,
            marker_color=color,
            text=[_percent(float(p)) if p >= 8 else "" for p in pct],
            textposition="inside", insidetextanchor="middle",
            textfont=dict(color="#FFFFFF", size=11),
            customdata=[[int(n), int(t)] for n, t in
                        zip(data[count_col], data["entry_count"])],
            hovertemplate=(f"<b>%{{y}}</b><br>{escape(label)}"
                           "<br>Persentase: %{x:.1f}%"
                           "<br>Jumlah offer: %{customdata[0]}"
                           "<br>Total offer valid: %{customdata[1]}<extra></extra>"),
        ))
    fig.update_layout(barmode="stack", bargap=.27, legend_traceorder="normal",
                      legend=dict(orientation="h", x=.0, y=1.17,
                                  font=dict(size=10)), showlegend=True)
    fig.update_xaxes(title="Persentase Offer", range=[0, 100], ticksuffix="%",
                     title_font=dict(size=10), fixedrange=True)
    fig.update_yaxes(type="category", fixedrange=True)
    return _chart_base(fig, 270, margin=dict(l=104, r=20, t=35, b=40))


def _contribution_figure(groups: pd.DataFrame) -> go.Figure:
    if groups.empty:
        return _empty_chart()
    data = groups.sort_values("total_tsi", ascending=True)
    total = float(data["total_tsi"].sum())
    pct = data["total_tsi"].to_numpy() / total * 100 if total else np.zeros(len(data))
    fig = go.Figure(go.Bar(
        x=data["total_tsi"] / 1e12, y=data["business_group"], orientation="h",
        marker_color=BLUE,
        text=[f"{_money(v)}"
              for v, p in zip(data["total_tsi"], pct)],
        textposition="outside", textfont=dict(color=INK, size=10),
        customdata=[[_money(float(v), compact=False), int(n), _percent(float(p))]
                    for v, n, p in zip(data["total_tsi"], data["offers"], pct)],
        hovertemplate=("<b>%{y}</b><br>Total TSI: %{customdata[0]}"
                       "<br>Kontribusi: %{customdata[2]}"
                       "<br>Jumlah offer: %{customdata[1]}<extra></extra>"),
        cliponaxis=False,
    ))
    fig.update_layout(showlegend=False, bargap=.30)
    fig.update_xaxes(title="Total TSI (Triliun IDR)",
                     range=[0, max(float((data["total_tsi"] / 1e12).max()) * 1.50, .1)],
                     title_font=dict(size=10), fixedrange=True)
    fig.update_yaxes(type="category", fixedrange=True)
    return _chart_base(fig, 270, margin=dict(l=111, r=16, t=10, b=42))


# ---------------------------------------------------------------------------
# 4. TABEL HTML INTERAKTIF — HEADER NAVY, SORT, FILTER, SEARCH, SCROLLING
# ---------------------------------------------------------------------------

def _safe_json(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _interactive_table(table: pd.DataFrame) -> str:
    specs = [
        {"name": "No", "fmt": "int"},
        {"name": "TSI Band", "fmt": "text"},
        {"name": "Business Group", "fmt": "text"},
        {"name": "Total Offer", "fmt": "int"},
        {"name": "Total TSI (IDR)", "fmt": "money"},
        {"name": "Avg TSI (IDR)", "fmt": "money"},
        {"name": "Avg Entry Time (jam)", "fmt": "hours"},
        {"name": "Offer >3 Jam", "fmt": "int"},
        {"name": "NES Compliance", "fmt": "pct"},
        {"name": "Offer Entry Valid", "fmt": "int"},
    ]
    values = []
    for record in table.itertuples(index=False, name=None):
        values.append([None if pd.isna(v) else
                       (int(v) if isinstance(v, (np.integer, int)) else
                        float(v) if isinstance(v, (np.floating, float)) else str(v))
                       for v in record])
    template = r'''<!doctype html><html lang="id"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<style>
*{box-sizing:border-box}body{font-family:Inter,'Segoe UI',Arial,sans-serif;margin:0;
  background:#fff;color:#16345A;font-size:11px}
.toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:2px 0 10px}
.toolbar input,.toolbar select{height:33px;border:1px solid #C7D9EB;border-radius:7px;
  background:#fff;color:#17345D;padding:0 9px;outline:none;font-size:11px}
.toolbar input:focus,.toolbar select:focus{border-color:#0E64AD;box-shadow:0 0 0 2px #DCECFB}
.toolbar .search{flex:1 1 170px;min-width:150px}
.toolbar select{flex:0 1 150px;max-width:190px}
.toolbar button,.pager button{border:1px solid #C7D9EB;border-radius:7px;
  background:#F3F8FD;color:#0B4279;cursor:pointer;font-weight:750}
.toolbar button{height:33px;padding:0 12px;font-size:11px}
.toolbar button:hover,.pager button:not(:disabled):hover{background:#DDECFB}
.table-wrap{width:100%;overflow:auto;border:1px solid #C7D9EB;border-radius:8px;
  scrollbar-width:thin;max-height:265px}
table{width:100%;min-width:1050px;border-collapse:separate;border-spacing:0}
thead th{position:sticky;top:0;z-index:2;background:linear-gradient(180deg,#145B9D,#0B315E);
  color:#fff;font-size:11px;font-weight:800;text-align:center;padding:9px 7px;
  white-space:nowrap;cursor:pointer;user-select:none;border-right:1px solid #608DB9}
thead th:last-child{border-right:0}thead th:hover{background:#1769AC}
thead th:focus-visible{outline:2px solid #FFB944;outline-offset:-3px}
.arrow{font-size:9px;margin-left:4px;color:#C8E6FF}
tbody td{padding:8px 7px;text-align:center;line-height:1.2;white-space:nowrap;
  border-right:1px solid #D7E4F2;border-bottom:1px solid #D7E4F2;
  color:#15365E;font-size:11px;font-weight:600}
tbody td:last-child{border-right:0}
tbody tr:nth-child(even){background:#EDF5FE}tbody tr:nth-child(odd){background:#fff}
tbody tr:hover{background:#DDEDFC}tbody tr:last-child td{border-bottom:0}
td.num{font-variant-numeric:tabular-nums;text-align:right;color:#123A68;font-weight:700}
td.seq{text-align:center;color:#58718E}td.left{text-align:left}
.status{display:inline-block;padding:4px 9px;min-width:70px;border-radius:99px;
  font-size:10px;font-weight:800;line-height:1.15}
.status.ok{background:#DCF7E7;color:#08723C}.status.mid{background:#FFF0C5;color:#8E6300}
.status.bad{background:#FFE0E6;color:#B92840}.status.na{background:#EDF2F8;color:#61778F}
.empty{text-align:center!important;color:#647C96;padding:20px!important}
.footer{display:flex;justify-content:space-between;align-items:center;
  gap:8px;flex-wrap:wrap;margin-top:9px;color:#58718E;font-size:11px}
.pager{display:flex;align-items:center;gap:7px}
.pager button{height:29px;padding:0 9px;font-size:11px}
.pager button:disabled{opacity:.4;cursor:default}
@media(max-width:720px){.toolbar .search{flex-basis:100%}
  .toolbar select{flex:1 1 115px;max-width:none}}
</style></head><body>
<div class="toolbar">
  <input id="search" class="search" type="search" placeholder="Cari data tabel..." aria-label="Cari data tabel"/>
  <select id="band" aria-label="Filter TSI Band"><option value="">Semua TSI Band</option></select>
  <select id="group" aria-label="Filter Business Group"><option value="">Semua Business Group</option></select>
  <button id="reset" type="button">Reset</button>
</div>
<div class="table-wrap"><table aria-label="TSI Performance Detail interaktif">
  <thead><tr id="head"></tr></thead><tbody id="body"></tbody></table></div>
<div class="footer"><span id="summary"></span></div>
<script>
'use strict';
const COLS=__COLS__,ROWS=__ROWS__,BAND_ORDER=__BANDS__;
const collator=new Intl.Collator('id',{numeric:true,sensitivity:'base'});
const fmtInt=new Intl.NumberFormat('id-ID',{maximumFractionDigits:0});
const fmtDec=new Intl.NumberFormat('id-ID',{minimumFractionDigits:2,maximumFractionDigits:2});
const fmtPct=new Intl.NumberFormat('id-ID',{minimumFractionDigits:1,maximumFractionDigits:1});
const byId=id=>document.getElementById(id);
const lower=v=>String(v??'').toLocaleLowerCase('id-ID');
const isNumeric=i=>['int','hours','pct','money'].includes(COLS[i].fmt);
let sortCol=-1,sortDesc=false;
function display(v,i){
  if(v===null||v===undefined||v==='')return '—';
  const kind=COLS[i].fmt,n=Number(v);
  if(kind==='int')return fmtInt.format(n);
  if(kind==='hours')return fmtDec.format(n)+' jam';
  if(kind==='pct')return fmtPct.format(n)+'%';
  if(kind==='money'){
    if(Math.abs(n)>=1e12)return 'Rp '+fmtDec.format(n/1e12)+' T';
    if(Math.abs(n)>=1e9)return 'Rp '+fmtDec.format(n/1e9)+' M';
    if(Math.abs(n)>=1e6)return 'Rp '+fmtDec.format(n/1e6)+' Jt';
    return 'Rp '+fmtInt.format(n);
  }
  return String(v);
}
function populate(selectId,index){
  const el=byId(selectId);
  const vals=[...new Set(ROWS.map(r=>r[index]).filter(v=>v!==null&&String(v)!==''))];
  vals.sort((a,b)=>index===1?BAND_ORDER.indexOf(String(a))-BAND_ORDER.indexOf(String(b)):collator.compare(String(a),String(b)));
  for(const v of vals){const opt=document.createElement('option');
    opt.value=String(v);opt.textContent=String(v);el.appendChild(opt);}
  el.addEventListener('change',()=>{render();});
}
populate('band',1);populate('group',2);
COLS.forEach((c,i)=>{
  const th=document.createElement('th');th.tabIndex=0;
  th.setAttribute('role','button');th.setAttribute('aria-label','Urutkan '+c.name);
  const name=document.createElement('span');name.textContent=c.name;th.appendChild(name);
  const arrow=document.createElement('span');arrow.className='arrow';arrow.id='arrow'+i;
  th.appendChild(arrow);
  const change=()=>{if(sortCol===i)sortDesc=!sortDesc;
    else{sortCol=i;sortDesc=isNumeric(i);}render();};
  th.addEventListener('click',change);
  th.addEventListener('keydown',event=>{
    if(event.key==='Enter'||event.key===' '){event.preventDefault();change();}});
  byId('head').appendChild(th);
});
function selected(){
  const query=lower(byId('search').value.trim());
  const band=byId('band').value,group=byId('group').value;
  const found=ROWS.map((values,index)=>({values,index})).filter(r=>{
    if(band&&String(r.values[1])!==band)return false;
    if(group&&String(r.values[2])!==group)return false;
    return !query||r.values.some((v,i)=>lower(v).includes(query)||lower(display(v,i)).includes(query));
  });
  if(sortCol>=0)found.sort((a,b)=>{
    const va=a.values[sortCol],vb=b.values[sortCol];
    if(va===null&&vb===null)return a.index-b.index;
    if(va===null)return 1;if(vb===null)return -1;
    const c=sortCol===1?BAND_ORDER.indexOf(String(va))-BAND_ORDER.indexOf(String(vb)):(isNumeric(sortCol)?Number(va)-Number(vb):collator.compare(String(va),String(vb)));
    return (sortDesc?-c:c)||(a.index-b.index);
  });
  return found;
}
function render(){
  const rows=selected(); const start=0, from=0, chunk=rows;
  const body=byId('body');body.replaceChildren();const fragment=document.createDocumentFragment();
  if(!chunk.length){const tr=document.createElement('tr'),td=document.createElement('td');
    td.colSpan=COLS.length;td.className='empty';td.textContent='Tidak ada data yang sesuai filter.';
    tr.appendChild(td);fragment.appendChild(tr);}
  for(const record of chunk){const tr=document.createElement('tr');
    record.values.forEach((v,i)=>{
      const td=document.createElement('td');
      if(isNumeric(i))td.classList.add('num');
      if(i===0)td.classList.add('seq');
      if(i===1||i===2)td.classList.add('left');
      if(COLS[i].fmt==='pct'&&v!==null){
        const badge=document.createElement('span');
        badge.className='status '+(Number(v)>=80?'ok':Number(v)>=70?'mid':'bad');
        badge.textContent=display(v,i);td.appendChild(badge);
      }else td.textContent=display(v,i);
      td.title=display(v,i);tr.appendChild(td);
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
  byId('search').value='';byId('band').value='';byId('group').value='';
  sortCol=-1;sortDesc=false;render();
});
render();
</script></body></html>'''
    return (template.replace("__COLS__", _safe_json(specs))
            .replace("__ROWS__", _safe_json(values))
            .replace("__BANDS__", _safe_json(list(BANDS))))


# ---------------------------------------------------------------------------
# 5. INSIGHTS DINAMIS
# ---------------------------------------------------------------------------

def _insight_card(tone: str, icon: str, title: str, text: str) -> str:
    return (f'<div class="nes-tsi-insight {tone}">' + _svg(icon)
            + f'<div><strong>{escape(title)}</strong>'
            + f'<span>{escape(text)}</span></div></div>')


def _insights(frame: pd.DataFrame, bands: pd.DataFrame,
              groups: pd.DataFrame, stats: dict) -> str:
    if not stats["tsi_count"]:
        distribution = "Belum ada nilai TSI valid yang dapat dianalisis."
    else:
        lead_band = bands.sort_values("offers", ascending=False).iloc[0]
        if groups.empty:
            distribution = (f"Offer paling banyak pada TSI {lead_band['band']} "
                            f"({_percent(100*lead_band['offers']/stats['tsi_count'])}).")
        else:
            lead_group = groups.sort_values("total_tsi", ascending=False).iloc[0]
            distribution = (
                f"Offer terbanyak pada TSI {lead_band['band']} "
                f"({_percent(100*lead_band['offers']/stats['tsi_count'])}). "
                f"Kontribusi nilai TSI terbesar dari {lead_group['business_group']} "
                f"({_percent(100*lead_group['total_tsi']/stats['total'])})."
            )
    eligible = bands.loc[bands["entry_count"] >= 5]
    if eligible.empty:
        operational = "Belum cukup offer dengan TSI dan Entry Time valid untuk membandingkan rata-rata antarkategori."
    else:
        fastest = eligible.sort_values("avg_hours").iloc[0]
        slowest = eligible.sort_values("avg_hours", ascending=False).iloc[0]
        operational = (
            f"Rata-rata Entry Time {fastest['band']} {_decimal(fastest['avg_hours'])} jam "
            f"dan {slowest['band']} {_decimal(slowest['avg_hours'])} jam "
            f"(masing-masing ≥5 offer valid). Pola ini bukan bukti sebab-akibat."
        )
    reliable = bands.loc[bands["entry_count"] >= 10]
    if reliable.empty:
        priority = "Belum ada band dengan minimal 10 Entry Time valid; evaluasi kepatuhan per band perlu kehati-hatian."
    else:
        lowest = reliable.sort_values("compliance").iloc[0]
        priority = (
            f"Compliance terendah terdapat pada TSI {lowest['band']} "
            f"({_percent(lowest['compliance'])}, {_count(lowest['entry_count'])} offer valid). "
            "Prioritaskan peninjauan proses tanpa mengasumsikan TSI sebagai penyebab keterlambatan."
        )
    return ('<div class="nes-tsi-insights">'
            + _heading("bulb", "TSI Insights", "Temuan utama terkait nilai TSI dan kinerja operasional")
            + '<div class="nes-tsi-insights-list">'
            + _insight_card("blue", "shield", "TSI Distribution Insight", distribution)
            + _insight_card("yellow", "bars", "Operational Performance Insight", operational)
            + _insight_card("pink", "warning", "Priority Attention", priority)
            + '</div></div>')


# ---------------------------------------------------------------------------
# 6. RENDER HALAMAN
# ---------------------------------------------------------------------------

def render() -> None:
    """Page 5: dipanggil oleh app.py melalui st.Page(tsi.render)."""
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
    missing_tsi = int((~offers["tsi_idr"].gt(0)).sum())
    if missing_tsi: st.caption(f"{missing_tsi} offer tanpa TSI positif tidak masuk analisis nilai TSI.")
    try:
        frame = _prepare(offers)
    except ValueError as error:
        st.error(str(error))
        return

    stats = _stats(frame)
    old = _previous_stats(all_offers, filters)
    bands = _band_summary(frame)
    groups = _group_summary(frame)
    detail = _detail(frame)

    kpis = [
        ("layers", "Total TSI", _money(stats["total"]),
         f'Total nilai TSI valid dalam IDR ({_count(stats["tsi_count"])} offer)',
         _delta(stats["total"], old["total"] if old else None,
                kind="relative", higher_better=True)),
        ("bars", "Average TSI per Offer", _money(stats["average"]),
         "Rata-rata TSI per offer valid",
         _delta(stats["average"], old["average"] if old else None,
                kind="relative", higher_better=True)),
        ("clock", "Avg Entry Time",
         _decimal(stats["avg_hours"]) + " jam" if np.isfinite(stats["avg_hours"]) else "—",
         f'Rata-rata waktu pemrosesan ({_count(stats["joint_count"])} offer valid)',
         _delta(stats["avg_hours"], old["avg_hours"] if old else None,
                kind="hours", higher_better=False)),
        ("shield", "NES Compliance Rate", _percent(stats["compliance"]),
         f'{_count(stats["compliant_count"])} dari {_count(stats["joint_count"])} offer valid ≤{int(TARGET)} jam',
         _delta(stats["compliance"], old["compliance"] if old else None,
                kind="pp", higher_better=True)),
    ]
    for col, values in zip(st.columns(4, gap="small"), kpis):
        with col:
            st.markdown(_kpi(*values), unsafe_allow_html=True)

    # Baris pertama: dua grafik BIRU sesuai JPG final.
    st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    left, right = st.columns(2, gap="medium", vertical_alignment="top")
    with left:
        with st.container(key="nes_tsi_distribution_card"):
            st.markdown(_heading("bars", "Offer Distribution by TSI Band",
                        "Jumlah dan persentase offer per rentang TSI"),
                        unsafe_allow_html=True)
            st.plotly_chart(_distribution_figure(bands), width="stretch",
                            key="nes_tsi_distribution_plot",
                            config={"displaylogo": False, "displayModeBar": False})
    with right:
        with st.container(key="nes_tsi_entry_card"):
            st.markdown(_heading("clock", "Average Entry Time by TSI Band",
                        "Rata-rata Entry Time dibandingkan target NES (3 jam)"),
                        unsafe_allow_html=True)
            st.plotly_chart(_entry_figure(bands), width="stretch",
                            key="nes_tsi_entry_plot",
                            config={"displaylogo": False, "displayModeBar": False})

    # Baris kedua: compliance teal/red, contribution tetap biru yang sama.
    st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    left, right = st.columns(2, gap="medium", vertical_alignment="top")
    with left:
        with st.container(key="nes_tsi_compliance_card"):
            st.markdown(_heading("shield", "NES Compliance by TSI Band",
                        "Proporsi offer ≤3 jam dan >3 jam per rentang TSI"),
                        unsafe_allow_html=True)
            st.plotly_chart(_compliance_figure(bands), width="stretch",
                            key="nes_tsi_compliance_plot",
                            config={"displaylogo": False, "displayModeBar": False})
    with right:
        with st.container(key="nes_tsi_contribution_card"):
            st.markdown(_heading("layers", "TSI Contribution by Business Group",
                        "Total nilai TSI dan persentase kontribusi per Business Group"),
                        unsafe_allow_html=True)
            st.plotly_chart(_contribution_figure(groups), width="stretch",
                            key="nes_tsi_contribution_plot",
                            config={"displaylogo": False, "displayModeBar": False})

    # Baris terakhir: SATU tabel interaktif + insights dengan judul TSI Insights.
    st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    detail_col, insights_col = st.columns([1.58, 1.0], gap="medium",
                                        vertical_alignment="top")
    with detail_col:
        with st.container(key="nes_tsi_detail_card"):
            st.markdown(_heading("table", "TSI Performance Detail",
                        "Ringkasan TSI, Entry Time, dan NES Compliance per TSI Band dan Business Group"),
                        unsafe_allow_html=True)
            components.html(_interactive_table(detail), height=345, scrolling=True)
            st.download_button(
                "⬇ Unduh seluruh TSI Performance Detail (CSV)",
                data=detail.to_csv(index=False).encode("utf-8-sig"),
                file_name="NES_TSI_Performance_Detail.csv", mime="text/csv",
                key="nes_tsi_detail_download",
            )
    with insights_col:
        st.markdown(_insights(frame, bands, groups, stats), unsafe_allow_html=True)

    # Keterangan audit tetap kecil, bukan banner kualitas data yang mengganggu.
    if stats["excluded_tsi"] or stats["excluded_entry"]:
        st.caption(
            "Cakupan analisis TSI: "
            f'{_count(stats["tsi_count"])} offer dengan TSI IDR valid; '
            f'{_count(stats["excluded_tsi"])} offer tanpa TSI IDR valid; '
            f'{_count(stats["excluded_entry"])} offer dengan TSI valid tetapi Entry Time tidak valid. '
            "Data tidak valid tidak dianggap compliant maupun late."
        )
