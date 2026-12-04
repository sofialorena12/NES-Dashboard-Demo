"""PAGE 1 — Executive Overview. Blueprint disepakati November 2026."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nes.metrics import (
    filter_offers, group_summary, overview_trend, previous_period_comparison,
    summarize, time_distribution,
)
from nes.settings import COLOR, NES_TARGET_HOURS
from nes.ui import (
    empty_state, fmt_count, fmt_hours, fmt_percent, initial_zoom_xaxis,
    insight_cards, kpi_card, plot, plot_layout, section_heading,
)


def _comparison_text(result: dict | None, metric: str, kind: str) -> tuple[str, str]:
    if result is None:
        return "Perbandingan tidak tersedia", ""
    a, b, label = result["current"][metric], result["previous"][metric], result["label"]
    if pd.isna(a) or pd.isna(b):
        return "Perbandingan tidak tersedia", ""
    if kind == "pp":
        difference = a - b
        text = f"{'↑' if difference > 0 else '↓' if difference < 0 else '→'} {abs(difference):.1f} p.p. {label}"
        return text.replace(".", ","), "good" if difference > 0 else "bad" if difference < 0 else ""
    if b == 0:
        return "Perbandingan tidak tersedia", ""
    difference = (a - b) / abs(b) * 100
    direction = "↑" if difference > 0 else "↓" if difference < 0 else "→"
    # Total Offer adalah indikator volume, jadi tidak otomatis merah/hijau.
    tone = "neutral" if kind == "neutral" else (
        "good" if (difference < 0 if kind == "lower" else difference > 0)
        else "bad" if difference else ""
    )
    return f"{direction} {fmt_percent(abs(difference))} {label}", tone


def _make_trend(trend: pd.DataFrame, grain: str) -> go.Figure:
    fig = go.Figure()
    n = len(trend)
    x = list(range(n))
    fig.add_trace(go.Scatter(x=x, y=trend["avg"], name="Avg Entry Time",
                             mode="lines+markers+text" if n <= 6 else "lines+markers",
                             text=[fmt_hours(v, False) for v in trend["avg"]] if n <= 6 else None,
                             textposition="top center", textfont=dict(color=COLOR["navy"], size=11),
                             line=dict(color=COLOR["navy"], width=3),
                             marker=dict(size=9, color=COLOR["blue"]),
                             customdata=trend["offers"],
                             hovertemplate="%{y:.2f} jam<br>Total Offer: %{customdata:,}<extra>%{fullData.name}</extra>"))
    fig.add_hline(y=NES_TARGET_HOURS, line_color=COLOR["red"],
                  line_dash="dash", line_width=2,
                  annotation_text="Target ≤3 jam", annotation_position="top right",
                  annotation_font_color=COLOR["red"])
    fig.update_xaxes(tickmode="array", tickvals=x,
                     ticktext=trend["period"].tolist(), tickangle=0 if n < 6 else -30)
    ceiling = max(4, float(trend["avg"].max()) * 1.25) if trend["avg"].notna().any() else 4
    fig.update_yaxes(title_text="Avg Entry Time (jam)", range=[0, ceiling])
    plot_layout(fig, height=170, margin_top=18)
    fig.update_layout(margin=dict(l=47, r=13, t=18, b=26), showlegend=False)
    initial_zoom_xaxis(fig, n)
    return fig


def _make_volume(trend: pd.DataFrame) -> go.Figure:
    n = len(trend)
    x = list(range(n))
    total = max(1, int(trend["offers"].sum()))
    fig = go.Figure(go.Bar(x=x, y=trend["offers"], name="Jumlah Offer",
                           marker_color=COLOR["navy"], marker_line_width=0,
                           text=[fmt_count(v) for v in trend["offers"]],
                           textposition="outside" if n <= 6 else "none",
                           customdata=trend["offers"] / total * 100,
                           hovertemplate="%{y:,.0f} offer<br>Kontribusi: %{customdata:.1f}%<extra>%{fullData.name}</extra>"))
    fig.update_xaxes(tickmode="array", tickvals=x, ticktext=trend["period"].tolist(),
                     tickangle=0 if n < 6 else -30)
    fig.update_yaxes(title_text="Jumlah Offer", rangemode="tozero")
    plot_layout(fig, height=170, margin_top=18)
    fig.update_layout(margin=dict(l=44, r=15, t=18, b=26), showlegend=False)
    initial_zoom_xaxis(fig, n)
    return fig


def _make_distribution(offers: pd.DataFrame) -> go.Figure:
    d = time_distribution(offers)
    colors = ("#245A96", "#E9AA38", "#D5545A")
    fig = go.Figure()
    for i, row in d.iterrows():
        value = float(row["percentage"])
        fig.add_trace(go.Bar(y=[""], x=[value], name=row["band"],
                             orientation="h", marker_color=colors[i],
                             text=[fmt_percent(value) if value >= 8 else ""],
                             textposition="inside", insidetextanchor="middle",
                             textfont=dict(color="white", size=12),
                             customdata=[int(row["offers"])],
                             hovertemplate="%{x:.1f}%<br>Jumlah: %{customdata:,} offer<extra>" + row["band"] + "</extra>"))
    fig.update_layout(barmode="stack", bargap=.38,
                      legend=dict(orientation="h", x=.15, y=-.30, font=dict(size=12)))
    fig.update_xaxes(range=[0, 100], visible=False)
    fig.update_yaxes(visible=False)
    plot_layout(fig, height=167, margin_top=5)
    fig.update_layout(margin=dict(l=22, r=22, t=7, b=42),
                      legend=dict(orientation="h", x=.5, xanchor="center", y=-.25, font=dict(size=11), traceorder="normal"))
    return fig


def _make_groups(offers: pd.DataFrame) -> go.Figure:
    g = group_summary(offers)
    if g.empty:
        return go.Figure()
    fig = go.Figure(go.Bar(y=g["group"], x=g["avg"], orientation="h",
                           marker_color=COLOR["navy"], name="Avg Entry Time",
                           text=[fmt_hours(v, False) for v in g["avg"]],
                           textposition="outside",
                           customdata=list(zip(g["offers"], g["compliance"])),
                           hovertemplate="%{y}<br>Avg: %{x:.2f} jam<br>Offer: %{customdata[0]:,.0f}<br>Compliance: %{customdata[1]:.1f}%<extra></extra>"))
    fig.add_vline(x=NES_TARGET_HOURS, line_dash="dash", line_color=COLOR["red"], line_width=2)
    fig.data[0].showlegend = False
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines",
                             line=dict(color=COLOR["red"], dash="dash", width=2),
                             name="Target NES: 3 jam", showlegend=True, hoverinfo="skip"))
    fig.update_xaxes(title="Avg Entry Time (jam)", range=[0, max(4, float(g["avg"].max()) * 1.23) if g["avg"].notna().any() else 4])
    fig.update_yaxes(autorange="reversed", title_text="")
    plot_layout(fig, height=170, margin_top=23)
    fig.update_layout(margin=dict(l=105, r=29, t=8, b=48), showlegend=True,
                      legend=dict(orientation="h", x=.5, xanchor="center", y=-.55, font=dict(size=10), itemclick=False, itemdoubleclick=False),
                      bargap=.36)
    return fig


def _insights(stats: dict, trend: pd.DataFrame, offers: pd.DataFrame) -> list[dict]:
    if stats["valid"] == 0:
        return [{"title": "Ringkasan Kinerja", "text": "Belum ada Entry Time valid pada filter ini.", "tone": "warn"},
                {"title": "Tren dan Temuan Utama", "text": "Tren belum dapat dihitung.", "tone": ""},
                {"title": "Area Perhatian", "text": "Periksa kelengkapan DATE EMAIL dan START WF.", "tone": "danger"}]
    status = "berada dalam" if stats["avg"] <= NES_TARGET_HOURS else "melampaui"
    late_rate = 100 * stats["late"] / stats["valid"]
    status_desc = (f"Rata-rata {fmt_hours(stats['avg'])} {status} target NES. "
                   f"{fmt_percent(late_rate, 2)} offer valid melampaui 3 jam.")
    valid_trend = trend.loc[trend["avg"].notna()]
    if len(valid_trend) >= 2:
        peak = valid_trend.loc[valid_trend["avg"].idxmax()]
        low = valid_trend.loc[valid_trend["avg"].idxmin()]
        if peak["avg"] == low["avg"]:
            trend_desc = f"Rata-rata Entry Time sama pada {len(valid_trend)} periode dengan data valid."
        else:
            trend_desc = (f"Rata-rata tertinggi pada {peak['period']} ({fmt_hours(peak['avg'])}); "
                          f"terendah pada {low['period']} ({fmt_hours(low['avg'])}).")
    elif len(valid_trend) == 1:
        only = valid_trend.iloc[0]
        trend_desc = (f"{only['period']}: {fmt_count(only['offers'])} offer. "
                      "Belum cukup periode valid untuk membandingkan tren.")
    else:
        trend_desc = "Belum ada tren dengan Entry Time valid."
    groups = group_summary(offers).dropna(subset=["avg"])
    above = groups.loc[groups["avg"] > NES_TARGET_HOURS]
    if not above.empty:
        worst = above.loc[above["avg"].idxmax()]
        attention = (f"{worst['group']} memiliki rata-rata tertinggi ({fmt_hours(worst['avg'])}; "
                     f"{fmt_count(worst['valid'])} offer valid). "
                     f"{len(above)} dari {len(groups)} group valid melampaui target rata-rata.")
    elif stats["late"]:
        attention = (f"Seluruh group dengan data valid memiliki rata-rata dalam target, tetapi "
                     f"{fmt_count(stats['late'])} offer masih terlambat.")
    else:
        attention = "Tidak ada offer valid yang melampaui target pada filter ini."
    return [{"title": "Ringkasan Kinerja", "text": status_desc, "tone": ""},
            {"title": "Tren dan Temuan Utama", "text": trend_desc, "tone": ""},
            {"title": "Area Perhatian", "text": attention, "tone": "danger" if stats["late"] else ""}]


def render() -> None:
    all_offers = st.session_state["nes_bundle"].offers
    selected = st.session_state.get("nes_filters", {})
    offers = filter_offers(all_offers, selected)
    if offers.empty:
        empty_state()
        return
    invalid = int((~offers["entry_valid"]).sum())
    if invalid: st.warning(f"{invalid} offer tanpa Entry Time valid; tidak masuk indikator durasi.")

    stats = summarize(offers)
    compare = previous_period_comparison(all_offers, selected)
    d_total, t_total = _comparison_text(compare, "offers", "neutral")
    d_avg, t_avg = _comparison_text(compare, "avg", "lower")
    d_ok, t_ok = _comparison_text(compare, "compliance", "pp")
    d_late, t_late = _comparison_text(compare, "late", "lower")
    if stats["valid"]:
        late_rate = 100 * stats["late"] / stats["valid"]
        late_sub = f"{fmt_percent(late_rate)} dari Entry Time valid"
        avg_badge = "Avg Sesuai NES" if stats["avg"] <= 3 else "Avg Tidak Sesuai NES"
    else:
        late_sub, avg_badge = "Persentase tidak terhitung", "Target NES ≤3 jam"
    cards = st.columns(4, gap="small")
    with cards[0]:
        kpi_card("▥", "Total Offer", fmt_count(stats["offers"]), "offers", "", d_total, t_total)
    with cards[1]:
        kpi_card("◴", "Average Entry Time", fmt_hours(stats["avg"]),
                 "", "amber",
                 d_avg, t_avg,
                 f"{avg_badge} · Target ≤3 jam")
    with cards[2]:
        kpi_card("✓", "% Offer ≤3 Jam", fmt_percent(stats["compliance"], 2),
                 f"{fmt_count(stats['ok'])} dari {fmt_count(stats['valid'])} offer valid",
                 "green", d_ok, t_ok)
    with cards[3]:
        kpi_card("⚠", "Offer >3 Jam", fmt_count(stats["late"]), "offers",
                 "red", d_late, t_late)

    trend, grain = overview_trend(offers)
    top_left, top_right = st.columns(2, gap="small")
    with top_left:
        with st.container(border=True):
            section_heading("↗", "Tren Average Entry Time",
                            "Perkembangan rata-rata entry time · Target NES ≤3 jam")
            plot(_make_trend(trend, grain), "exec_trend")
    with top_right:
        with st.container(border=True):
            section_heading("▥", "Jumlah Offer berdasarkan Periode",
                            "Total penawaran pada periode terpilih")
            plot(_make_volume(trend), "exec_volume")

    bottom_left, bottom_right = st.columns(2, gap="small")
    with bottom_left:
        with st.container(border=True):
            section_heading("◴", "Distribusi Entry Time", "Proporsi offer berdasarkan durasi entry time")
            if stats["valid"]:
                plot(_make_distribution(offers), "exec_distribution", lock_navigation=True)
            else:
                st.info("Distribusi tidak dapat dihitung: Entry Time belum tersedia.")
    with bottom_right:
        with st.container(border=True):
            section_heading("♙", "Business Group Performance", "Average entry time per business group")
            plot(_make_groups(offers), "exec_group", lock_navigation=True)

    insight_cards(_insights(stats, trend, offers))