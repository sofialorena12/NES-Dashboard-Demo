"""Komponen Streamlit yang dipakai bersama setiap halaman."""

from __future__ import annotations

from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from nes.metrics import month_name
from nes.settings import BASE_DIR, COLOR, NES_TARGET_HOURS


def setup_styles() -> None:
    css = (BASE_DIR / "assets" / "style.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def brand_header() -> None:
    st.markdown("""
    <div class="nes-banner">
      <div class="nes-brand"><span class="nes-mark"><i></i><i></i><i></i></span>
      <div><div class="nes-brand-name">NES Dashboard</div>
      <div class="nes-brand-detail">General Reinsurance Facultative Administration</div></div></div>
      <div class="nes-banner-pill">Operational Entry Time Analytics</div>
    </div>""", unsafe_allow_html=True)


def navigation_bar(pages: list, active: str) -> None:
    """Navigasi custom yang tetap menggunakan routing Streamlit resmi."""
    sizes = [1.15, 1.15, 1.25, 1.48, .90, 1.18, 1.29]
    with st.container(key="nes_custom_navigation"):
        cols = st.columns(sizes, gap=None, vertical_alignment="center")
        for i, (col, page) in enumerate(zip(cols, pages)):
            with col:
                st.page_link(page, label=page.title, icon=page.icon, width="stretch")
    active_idx = next((i + 1 for i, page in enumerate(pages) if page.title == active), 1)
    st.markdown(
        '<style>.st-key-nes_custom_navigation [data-testid="stHorizontalBlock"]'
        f' > [data-testid="stColumn"]:nth-child({active_idx}) a'
        '{background:#0867bf!important;color:#fff!important;}</style>',
        unsafe_allow_html=True,
    )


def page_heading(title: str, subtitle: str) -> None:
    st.markdown(f'<div class="nes-page-heading"><h1>{escape(title)}</h1>'
                f'<p>{escape(subtitle)}</p></div>', unsafe_allow_html=True)


def section_heading(icon: str, title: str, subtitle: str = "") -> None:
    st.markdown(f'<div class="nes-section-title"><span class="nes-section-ico">{escape(icon)}</span>'
                f'{escape(title)}</div>' +
                (f'<div class="nes-section-sub">{escape(subtitle)}</div>' if subtitle else ""),
                unsafe_allow_html=True)


def section_frame(icon: str, title: str, subtitle: str = ""):
    # Dipakai dalam `with st.container(border=True):`, bukan container lain.
    section_heading(icon, title, subtitle)


def fmt_count(value: float | int) -> str:
    return f"{int(value):,}".replace(",", ".")


def fmt_hours(value: float, suffix: bool = True) -> str:
    if pd.isna(value):
        return "—"
    text = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return text + (" jam" if suffix else "")


def fmt_percent(value: float, digits: int = 1) -> str:
    if pd.isna(value):
        return "—"
    return f"{value:.{digits}f}".replace(".", ",") + "%"


def kpi_card(icon: str, label: str, value: str, subtitle: str,
             tone: str = "", delta: str = "Perbandingan tidak tersedia",
             delta_tone: str = "", target: str = "") -> None:
    icons = {
        "▥": '<path d="m12 2 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 17l9 5 9-5"/>',
        "◴": '<circle cx="12" cy="13" r="9"/><path d="M12 7v6l4 2M9 2h6"/>',
        "✓": '<circle cx="12" cy="12" r="10"/><path d="m7 12 4 4 7-8"/>',
        "⚠": '<path d="M10.3 3.4a2 2 0 0 1 3.4 0l8.4 14.2a2 2 0 0 1-1.7 3H3.6a2 2 0 0 1-1.7-3L10.3 3.4Z"/><path d="M12 9v5m0 3h.01"/>',
    }
    svg = ('<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" '
           'stroke="currentColor" stroke-width="2" stroke-linejoin="round" '
           'stroke-linecap="round">' + icons.get(icon, icons["▥"]) + '</svg>')
    tag = f'<div class="nes-kpi-target">{escape(target)}</div>' if target else ""
    st.markdown(f"""
    <div class="nes-kpi {escape(tone)}">
      <div class="nes-kpi-main">
        <div class="nes-kpi-icon">{svg}</div>
        <div><div class="nes-kpi-label">{escape(label)}</div>
          <div class="nes-kpi-value">{escape(value)}</div>
          {f'<div class="nes-kpi-sub">{escape(subtitle)}</div>' if subtitle else ''}{tag}</div>
      </div>
      <div class="nes-delta {escape(delta_tone)}">{escape(delta)}</div>
    </div>""", unsafe_allow_html=True)


def insight_cards(items: list[dict]) -> None:
    symbols = ("◎", "↗", "♧")
    cards = "".join(
        f'<div class="nes-insight {"blue" if i == 0 else "gold" if i == 1 else "pink"}">'
        f'<h4><span class="nes-insight-icon">{symbols[i]}</span> {escape(item["title"])}</h4>'
        f'<p>{escape(item["text"])}</p></div>'
        for i, item in enumerate(items)
    )
    st.markdown('<div class="nes-insights-wrap">'
                '<div class="nes-insights-heading">'
                '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">'
                '<path d="M5 2h10l5 5v15H5zM15 2v5h5M9 12h7M9 16h7"/></svg>'
                '<span>Executive<br>Insights</span></div>'
                f'<div class="nes-insights">{cards}</div></div>', unsafe_allow_html=True)


def plot_layout(fig: go.Figure, height: int = 300, margin_top: int = 15) -> go.Figure:
    fig.update_layout(
        height=height, template="plotly_white", paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Inter, Segoe UI, sans-serif", size=11,
                                                   color=COLOR["ink"]),
        margin=dict(l=34, r=30, t=margin_top, b=40),
        legend=dict(orientation="h", x=0.0, y=-0.22, font=dict(size=10)),
        hoverlabel=dict(bgcolor="#15395F", font=dict(color="#FFFFFF", size=12)),
    )
    fig.update_xaxes(showgrid=False, linecolor="#B8C7D9", tickfont=dict(size=10))
    fig.update_yaxes(gridcolor=COLOR["grid"], zeroline=False, tickfont=dict(size=10))
    return fig


PLOT_CONFIG = {"displaylogo": False, "scrollZoom": True,
               "modeBarButtonsToAdd": ["pan2d", "zoomIn2d", "zoomOut2d", "resetScale2d"]}


def plot(fig: go.Figure, key: str, *, lock_navigation: bool = False) -> None:
    if lock_navigation:
        # Tooltip tetap aktif, tetapi zoom (scroll, tombol, box, pan, double-click)
        # sepenuhnya tidak tersedia untuk grafik distribusi & business group.
        fig.update_xaxes(fixedrange=True)
        fig.update_yaxes(fixedrange=True)
        fig.update_layout(dragmode=False)
        config = {"displaylogo": False, "displayModeBar": False,
                  "scrollZoom": False, "doubleClick": False}
    else:
        config = PLOT_CONFIG
    st.plotly_chart(fig, width="stretch", config=config, key=key)


def initial_zoom_xaxis(fig: go.Figure, length: int, limit: int = 8, key: str = "") -> None:
    """X numerik + range slider agar seri panjang bisa di-PAN/ZOOM tanpa memanjang."""
    if length > limit:
        fig.update_xaxes(range=[-0.5, limit - 0.5], rangeslider=dict(visible=True, thickness=.09),
                         fixedrange=False)
    else:
        fig.update_xaxes(range=[-.5, max(.5, length - .5)], fixedrange=False)


def selected_context(filters: dict, options: dict) -> str:
    months = options.get("months", []) if filters.get("months") is None else filters["months"]
    weeks = options.get("weeks", []) if filters.get("weeks") is None else filters["weeks"]
    groups = options.get("groups", []) if filters.get("groups") is None else filters["groups"]
    m = "Semua Bulan" if filters.get("months") is None else ", ".join(month_name(x) for x in months)
    w = "Semua Minggu" if filters.get("weeks") is None else ", ".join(f"M{n}" for n in weeks)
    g = "Semua Group" if filters.get("groups") is None else ", ".join(groups)
    return f"{m} · {w} · {g}"


FILTER_FIELDS = ("months", "weeks", "groups")


def _sync_filter_draft(options: dict) -> None:
    state = st.session_state
    active = state.setdefault("nes_filters", dict.fromkeys(FILTER_FIELDS))
    for field in FILTER_FIELDS:
        key = f"_draft_{field}"
        current = list(options[field])
        previous = state.get(f"_filter_options_{field}")
        if key not in state:
            state[key] = current if active.get(field) is None else [v for v in current if v in active[field]]
        elif previous != current:
            old = state[key]
            state[key] = current if previous is not None and set(old) == set(previous) else [v for v in current if v in old]
        state[f"_filter_options_{field}"] = current


def apply_filter_from_draft(options: dict) -> None:
    selected = {}
    for field in FILTER_FIELDS:
        picked = [v for v in options[field] if v in st.session_state.get(f"_draft_{field}", [])]
        selected[field] = None if set(picked) == set(options[field]) else picked
    st.session_state["nes_filters"] = selected


def reset_filter_to_all(options: dict) -> None:
    # Reset draft; dashboard changes only after Terapkan.
    for field in FILTER_FIELDS:
        st.session_state[f"_draft_{field}"] = list(options[field])


def _toggle_filter_option(field, value, widget_key, values):
    picked = set(st.session_state[f"_draft_{field}"])
    if st.session_state[widget_key]:
        picked.add(value)
    else:
        picked.discard(value)
    st.session_state[f"_draft_{field}"] = [v for v in values if v in picked]


def _set_filter_group(field, values, selected):
    st.session_state[f"_draft_{field}"] = list(values) if selected else []


def _compact_filter_group(field, title, values, format_func, all_label, unit):
    picked = st.session_state[f"_draft_{field}"]
    if not values:
        summary = "Tidak ada data"
    elif len(picked) == len(values):
        summary = all_label
    elif len(picked) == 1:
        summary = format_func(picked[0])
    elif not picked:
        summary = "Tidak ada pilihan"
    else:
        summary = f"{len(picked)} {unit} dipilih"
    st.markdown(f'<div class="nes-filter-label">{escape(title)}</div>', unsafe_allow_html=True)
    with st.expander(summary, expanded=False):
        all_selected = bool(values) and len(picked) == len(values)
        st.button("Kosongkan Semua" if all_selected else "Pilih Semua",
                  key=f"_filter_all_{field}", disabled=not values,
                  on_click=_set_filter_group, args=(field, values, not all_selected), width="stretch")
        with st.container(height=180 if len(values) > 6 else "content", border=False):
            for value in values:
                widget_key = f"_filter_check_{field}_{value}"
                st.session_state[widget_key] = value in picked
                st.checkbox(format_func(value), key=widget_key,
                            on_change=_toggle_filter_option,
                            args=(field, value, widget_key, values))


def global_filter_toolbar(options: dict, demo: bool, warnings: list[str], file_count: int,
                          title: str = "Executive Overview", subtitle: str = "") -> None:
    """Toolbar global yang rapi dan konsisten untuk ketujuh halaman.

    Catatan kualitas data tetap tersimpan di bundle.warnings, tetapi tidak
    ditampilkan sebagai expander/banner di atas dashboard.
    """
    _sync_filter_draft(options)

    active_filters = st.session_state["nes_filters"]
    active_count = sum(
        active_filters.get(field) is not None
        for field in ("months", "weeks", "groups")
    )
    caption = (
        '<div class="nes-filter-caption">Filter aktif: '
        + escape(selected_context(active_filters, options))
        + '</div>'
        if active_count else ""
    )

    # Judul, subtitle, dan keterangan filter berada di SATU blok HTML.
    # Ini mencegah caption menimpa elemen di bawahnya saat browser di-zoom.
    heading = (
        '<div class="nes-page-heading">'
        '<span class="nes-heading-bars"><i></i><i></i><i></i></span>'
        '<div class="nes-heading-copy">'
        f'<h1>{escape(title)}</h1>'
        f'<p>{escape(subtitle)}</p>'
        f'{caption}'
        '</div></div>'
    )

    with st.container(key="nes_global_toolbar"):
        left, right = st.columns([0.84, 0.16], vertical_alignment="center", gap="small")
        with left:
            st.markdown(heading, unsafe_allow_html=True)
        with right:
            with st.popover(
                "Filter" + (f" ({active_count})" if active_count else ""),
                icon=":material/filter_alt:",
                width="stretch",
            ):
                with st.container(key="nes_compact_filter"):
                    st.markdown("**Filter Global**")
                    _compact_filter_group("months", "Bulan", options["months"], month_name, "Semua bulan", "bulan")
                    _compact_filter_group("weeks", "Minggu Operasional", options["weeks"], lambda v: f"Minggu {v}", "Semua minggu", "minggu")
                    _compact_filter_group("groups", "Business Group", options["groups"], str, "Semua business group", "group")
                    reset_col, apply_col = st.columns(2, gap="small")
                    with reset_col:
                        st.button("Reset", width="stretch", key="nes_filter_reset",
                                  on_click=reset_filter_to_all, args=(options,))
                    with apply_col:
                        st.button("Terapkan", type="primary", width="stretch", key="nes_filter_apply",
                                  on_click=apply_filter_from_draft, args=(options,))

    if demo:
        st.markdown(
            '<div class="nes-preview"><b>MODE DEMO</b> · '
            'Data contoh hanya untuk menguji tampilan. '
            'Tambahkan Excel mingguan ke <code>data/raw/</code> '
            'agar seluruh halaman memakai data sumber.</div>',
            unsafe_allow_html=True,
        )

    # Tidak ada lagi "1 catatan kualitas data / kalender" di halaman dashboard.
    # `warnings` dan `file_count` sengaja tetap ada di parameter agar app.py
    # dan pipeline Excel tidak perlu diubah.


def empty_state() -> None:
    st.info("Tidak ada offer untuk kombinasi filter ini. Klik Filter → Reset → Terapkan.")
