"""NES Admin Facultative RU — pintu masuk Streamlit.

Run dari folder proyek: `streamlit run app.py`.
"""

from __future__ import annotations

import streamlit as st

from nes.data_pipeline import folder_signature, load_from_folder, save_decision
from nes.metrics import available_filters
from nes.settings import RAW_DIR
from nes.ui import brand_header, global_filter_toolbar, navigation_bar, setup_styles
from views import admin, business, compliance, executive, explorer, tsi, weekly


st.set_page_config(page_title="NES Dashboard | Admin Facultative RU", page_icon="📊",
                   layout="wide", initial_sidebar_state="collapsed")
setup_styles()


@st.cache_data(show_spinner="Memproses seluruh file Excel NES...")
def cached_bundle(signature: tuple):
    # signature adalah cache key: tambah/ubah file → proses ulang otomatis.
    return load_from_folder(RAW_DIR)


signature = folder_signature(RAW_DIR)
bundle = cached_bundle(signature)
st.session_state["nes_bundle"] = bundle
st.session_state["nes_source_signature"] = signature


@st.fragment(run_every="30s")
def poll_folder_changes() -> None:
    """Jika Excel baru/diubah, lakukan rerun penuh agar semua grafik diperbarui."""
    if folder_signature(RAW_DIR) != st.session_state.get("nes_source_signature"):
        st.cache_data.clear()
        st.rerun(scope="app")


pages = [
    st.Page(executive.render, title="Executive Overview", icon=":material/home:", url_path="executive", default=True),
    st.Page(weekly.render, title="Weekly Performance", icon=":material/calendar_month:", url_path="weekly"),
    st.Page(business.render, title="Business Performance", icon=":material/bar_chart:", url_path="business"),
    st.Page(compliance.render, title="NES Compliance Analysis", icon=":material/verified_user:", url_path="compliance"),
    st.Page(tsi.render, title="TSI Analysis", icon=":material/database:", url_path="tsi"),
    st.Page(admin.render, title="Admin Performance", icon=":material/groups:", url_path="admin"),
    st.Page(explorer.render, title="Data Explorer", icon=":material/storage:", url_path="explorer"),
]
navigation = st.navigation(pages, position="hidden")
# Header dan navigasi dikelompokkan agar tidak saling menimpa.
# Berlaku konsisten untuk ketujuh halaman.
with st.container(key="nes_top_shell"):
    brand_header()
    navigation_bar(pages, navigation.title)
st.info("MODE DEMO — DATA SINTETIS. Seluruh transaksi dan hasil analisis bersifat ilustratif, bukan kinerja aktual perusahaan.")
for warning in bundle.warnings:
    if not warning.startswith(("Tanggal DATE", "Ada ")) or "file gagal" in warning:
        st.warning(warning)
for conflict in bundle.conflicts or []:
    with st.expander("Konfirmasi sumber: " + conflict["period"], expanded=True):
        options_conf = {h:f"{n} ({count} offer)" for h,n,count in conflict["items"]}
        choice = st.radio("Sumber yang digunakan", list(options_conf)+(["both"] if conflict["both_safe"] else []), format_func=lambda h: options_conf.get(h,"Semua file (WF ID tidak tumpang tindih)"), index=None, key="conf_"+conflict["period"])
        if st.button("Simpan keputusan", key="save_"+conflict["period"], disabled=choice is None):
            save_decision(RAW_DIR, conflict["period"], conflict["hashes"] if choice=="both" else [choice], conflict["hashes"])
            st.rerun()
options = available_filters(bundle.offers)
subtitles = {
    "Executive Overview": "Ringkasan kinerja NES – New Excellence Services",
    "Weekly Performance": "Operational Entry Time & Weekly Performance Analysis",
    "Business Performance": "Analisis Business Group, COB, dan CLASS",
    "NES Compliance Analysis": "Kepatuhan individual dan rata-rata menurut grup dan kelas",
    "TSI Analysis": "Distribusi nilai pertanggungan dalam IDR",
    "Admin Performance": "Volume kerja dan kecepatan entry per Admin",
    "Data Explorer": "Eksplorasi dan penelusuran data penawaran",
}
global_filter_toolbar(options, bundle.demo, bundle.warnings,
                      int((bundle.file_log.get("Status") == "Terbaca").sum()) if not bundle.file_log.empty else 0,
                      title=navigation.title, subtitle=subtitles[navigation.title])
poll_folder_changes()
if bundle.offers.empty:
    st.info("Tidak ada data valid untuk ditampilkan. Periksa peringatan dan sumber data di atas.")
else:
    navigation.run()
