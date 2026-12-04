"""Shared skeleton untuk halaman yang blueprint-nya belum disetujui."""

from __future__ import annotations

from html import escape

import streamlit as st

from nes.metrics import filter_offers, summarize
from nes.ui import fmt_count


def render_placeholder(title: str, subtitle: str, sections: list[tuple[str, str]]) -> None:
    data = filter_offers(st.session_state["nes_bundle"].offers,
                         st.session_state.get("nes_filters"))
    stats = summarize(data)
    st.markdown(f'<div class="nes-alert"><b>Kerangka halaman siap</b> · Filter global dan data terhubung. '
                f'Cakupan aktif: {fmt_count(stats["offers"])} penawaran. '
                f'Visual/rumus detail halaman ini akan ditambahkan setelah blueprint disetujui.</div>',
                unsafe_allow_html=True)
    for i in range(0, len(sections), 2):
        cols = st.columns(2)
        for offset, (heading, description) in enumerate(sections[i:i+2]):
            with cols[offset]:
                with st.container(border=True):
                    st.markdown(f'<div class="nes-placeholder"><strong>{escape(heading)}</strong>'
                                f'<p>{escape(description)}</p><small>Slot visualisasi siap diisi.</small></div>',
                                unsafe_allow_html=True)
