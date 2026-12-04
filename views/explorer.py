"""NES Dashboard — Page 7 / Data Explorer.

PASANG: salin ke views/explorer.py dalam NES_Dashboard_Streamlit.
Jalankan proyek dari app.py; jangan menjalankan modul ini secara terpisah.

SUMBER DATA
  st.session_state['nes_bundle'].offers — dataset offer dari pipeline NES.
  st.session_state['nes_filters'] — filter global yang dipakai Page 1–6.

PRINSIP
  * Tampilkan SEMUA record dari bundle.offers, tetapi tabel detail hanya
    menampilkan kolom yang dipakai di Page 1–6 (bukan semua kolom pipeline).
  * Pencarian, filter lokal, sorting dengan klik header, pemilihan kolom,
    horizontal/vertical scroll, scrolling, dan unduh hasil filter CSV.
  * Cakupan analisis mengikuti aturan inklusi halaman NES, Admin, dan TSI.
  * NES pada level offer: Entry Time valid <= 3 jam hijau, > 3 jam merah.
    Nilai tidak valid/absen = abu-abu, bukan otomatis terlambat.
  * Semua angka dihitung dari dataset aktif, tidak ada data ilustrasi.

CATATAN UNDUHAN
  - Tombol Streamlit: dataset sumber (semua kolom asli), filter GLOBAL.
  - Tombol di tabel: semua baris hasil filter LOKAL, hanya variabel
    relevan Page 1–6, bukan hanya halaman yang sedang ditampilkan.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from html import escape
import json
import math
import re

import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from nes.metrics import filter_offers
from nes.settings import NES_TARGET_HOURS
from nes.ui import empty_state
from views import admin as admin_view, tsi as tsi_view


NAVY = "#104E90"
BLUE = "#10529A"
TEAL = "#176A70"
RED = "#E43C49"
TARGET = float(NES_TARGET_HOURS)

PAGE_CSS = r"""
<style>
[data-testid="stMainBlockContainer"]:has(.st-key-nes_exp_table_card) {max-width:1680px!important;width:calc(100% - 28px)!important;padding-left:20px!important;padding-right:20px!important}
.nes-exp-grid,.nes-exp-coverage,.nes-exp-heading {font-family:Inter,'Segoe UI',Arial,sans-serif;color:#102951}
.nes-exp-grid {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin:12px 0 18px}
.nes-exp-kpi {display:flex;align-items:center;gap:16px;min-height:132px;padding:20px;background:white;border:1px solid #c4d8ef;border-radius:14px;box-shadow:0 3px 8px #173f6910;box-sizing:border-box}
.nes-exp-icon {flex:0 0 42px;color:#1257a5}
.nes-exp-icon svg,.nes-exp-heading svg,.nes-exp-coverage svg {width:38px;height:38px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.nes-exp-kpi-label {font-size:16px;font-weight:650;line-height:1.3}
.nes-exp-kpi-value {font-size:clamp(24px,2.3vw,36px);font-weight:800;line-height:1.15;margin-top:8px;letter-spacing:-.6px;overflow-wrap:anywhere}
.nes-exp-kpi-sub {font-size:12px;color:#526b86;margin-top:6px;line-height:1.3}
.st-key-nes_exp_table_card,.st-key-nes_exp_legend_card {background:#fff!important;border:1px solid #c4d8ef!important;border-radius:14px!important;padding:22px!important;box-shadow:0 3px 8px #173f6910!important;min-width:0!important}
.st-key-nes_exp_table_card [data-testid="stIFrame"] {width:100%!important;display:block}
.st-key-nes_exp_table_card [data-testid="stDownloadButton"] button {background:#f2f6fc!important;color:#163d70!important;border:1px solid #c4d8ef!important;min-height:40px!important;font-size:14px!important}
.nes-exp-heading {display:flex;gap:12px;align-items:center;margin-bottom:10px}
.nes-exp-heading svg {flex:0 0 34px;color:#1257a5}
.nes-exp-heading strong {display:block;font-size:25px;font-weight:800;line-height:1.2}
.nes-exp-heading small {display:block;font-size:15px;color:#405b7a;margin-top:4px}
.nes-exp-coverage {display:grid;grid-template-columns:1.25fr repeat(3,1fr);gap:0;align-items:stretch}
.nes-exp-coverage-intro {padding:8px 18px 8px 0}
.nes-exp-coverage-item {border-left:1px solid #c4d8ef;padding:10px 20px;display:flex;flex-direction:column;justify-content:center}
.nes-exp-coverage-label {font-size:15px;font-weight:750;display:flex;align-items:center;gap:8px}
.nes-exp-coverage-label svg {width:25px;height:25px;color:#1257a5;flex:none}
.nes-exp-coverage-value {font-size:32px;font-weight:800;line-height:1.2;margin:8px 0 4px;color:#102951}
.nes-exp-coverage-detail {font-size:13px;color:#405b7a;line-height:1.5}
.nes-exp-coverage-note {grid-column:1/-1;background:#edf4fd;border-radius:8px;padding:12px 15px;margin-top:16px;font-size:13px;line-height:1.5}
@media(max-width:1100px){.nes-exp-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.nes-exp-coverage{grid-template-columns:repeat(3,1fr)}.nes-exp-coverage-intro{grid-column:1/-1}.nes-exp-coverage-item:nth-child(2){border-left:0}}
@media(max-width:600px){.nes-exp-grid,.nes-exp-coverage{grid-template-columns:1fr}.nes-exp-coverage-item{border-left:0;border-top:1px solid #c4d8ef}.nes-exp-kpi{min-height:100px}}
</style>
"""

ICONS = {
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 4 18 4 18 0V5M3 12c0 4 18 4 18 0"/>',
    "layers": '<path d="m12 2 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 17l9 5 9-5"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 2v6M17 2v6M3 11h18"/>',
    "file": '<path d="M6 2h8l5 5v15H6zM14 2v6h5M9 13h7M9 17h7"/>',
    "table": '<rect x="2" y="3" width="20" height="18" rx="2"/><path d="M2 9h20M8 9v12M2 15h20"/>',
    "search": '<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 11v6M12 7h.01"/>',
}


def _svg(name: str) -> str:
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def _int(value: int) -> str:
    return f"{int(value):,}".replace(",", ".")


def _pct(n: int, total: int) -> str:
    return (f"{100 * n / total:.2f}" if total else "0,00").replace(".", ",") + "%"


def _heading(icon: str, title: str, subtitle: str) -> str:
    return (f'<div class="nes-exp-heading">{_svg(icon)}<div><strong>{escape(title)}</strong>'
            f'<small>{escape(subtitle)}</small></div></div>')


def _kpi(icon: str, label: str, value: str, subtitle: str) -> str:
    return (f'<div class="nes-exp-kpi"><div class="nes-exp-icon">{_svg(icon)}</div>'
            f'<div><div class="nes-exp-kpi-label">{escape(label)}</div>'
            f'<div class="nes-exp-kpi-value">{escape(value)}</div>'
            f'<div class="nes-exp-kpi-sub">{escape(subtitle)}</div></div></div>')


def _norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def _find_column(frame: pd.DataFrame, candidates: tuple[str, ...]) -> str | None:
    lookup = {_norm(col): str(col) for col in frame.columns}
    for candidate in candidates:
        if _norm(candidate) in lookup:
            return lookup[_norm(candidate)]
    return None


FAC_COLUMNS = ("fac_code", "fac code", "faccode", "fac_id", "offer_id",
               "no_offer", "quotation_no", "no_quotation", "reference_no")
# Tanggal operasional NES: penerimaan email dan awal workflow.
# OFFER DATE tidak dipakai sebagai tanggal di tabel Data Explorer.
EMAIL_DATE_COLUMNS = ("email_date", "date_email", "date email", "received_date")
START_WF_COLUMNS = ("start_wf", "start wf", "wf_start", "workflow_start")
ADMIN_COLUMNS = ("admin", "admin_name", "nama_admin", "entry_admin", "pic_admin")
COB_COLUMNS = ("cob", "line_of_business", "class_of_business")
CLASS_COLUMNS = ("class_", "class", "class_name", "kelas")
ENTRY_COLUMNS = ("entry_time_hours", "entry time hours", "entry_time", "response_time_admin")
GROUP_COLUMNS = ("business_group", "business group", "group", "business_category")
MONTH_COLUMNS = ("month", "bulan", "period_month")
WEEK_COLUMNS = ("operational_week", "operational week", "week", "minggu")
# Hanya kolom hasil konversi IDR yang boleh ditampilkan sebagai TSI (IDR).
TSI_IDR_COLUMNS = ("tsi_idr", "tsi_value_idr", "total_si_idr", "total_sum_insured_idr",
                   "tsi_converted_idr", "total_si_converted_idr")


def _is_blank(series: pd.Series) -> pd.Series:
    """NaN dan teks kosong/placeholder, tanpa menganggap angka 0 sebagai kosong."""
    text = series.astype("string").str.strip().str.lower()
    return (series.isna() | text.isin(["", "nan", "none", "null", "n/a", "na", "-"])) .fillna(True)


def _valid_entry(frame: pd.DataFrame, entry_col: str | None) -> pd.Series:
    if entry_col is None:
        return pd.Series(False, index=frame.index, dtype=bool)
    values = pd.to_numeric(frame[entry_col], errors="coerce")
    valid = values.notna() & np.isfinite(values) & values.ge(0)
    flag_col = _find_column(frame, ("entry_valid", "entry_time_valid"))
    if flag_col is not None:
        raw = frame[flag_col]
        if pd.api.types.is_bool_dtype(raw):
            flags = raw.fillna(False).astype(bool)
        else:
            flags = raw.astype("string").str.strip().str.lower().isin(
                ["true", "1", "yes", "y", "ya", "valid"])
        valid = valid & flags
    return valid.fillna(False).astype(bool)


def _status(frame: pd.DataFrame, entry_col: str | None) -> pd.Series:
    valid = _valid_entry(frame, entry_col)
    result = pd.Series("Tidak tersedia", index=frame.index, dtype="string")
    if entry_col is not None:
        hours = pd.to_numeric(frame[entry_col], errors="coerce")
        result.loc[valid & hours.le(TARGET)] = "Sesuai NES"
        result.loc[valid & hours.gt(TARGET)] = "Tidak Sesuai NES"
    return result


def _date_series(frame: pd.DataFrame, date_col: str | None) -> pd.Series:
    if date_col is None:
        return pd.Series(pd.NaT, index=frame.index, dtype="datetime64[ns]")
    # Hindari menafsirkan angka sebagai nanosecond timestamp.
    raw = frame[date_col]
    if pd.api.types.is_numeric_dtype(raw):
        return pd.Series(pd.NaT, index=frame.index, dtype="datetime64[ns]")
    return pd.to_datetime(raw, errors="coerce")


MONTHS = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")


def _date_coverage(dates: pd.Series) -> str:
    values = dates.dropna()
    if values.empty:
        return "—"
    start, end = values.min(), values.max()
    first = f"{MONTHS[start.month - 1]} {start.year}"
    last = f"{MONTHS[end.month - 1]} {end.year}"
    return first if first == last else f"{first} – {last}"


def _operational_coverage(frame: pd.DataFrame) -> tuple[str, str]:
    """Use the reporting month, not min/max of OFFER DATE.

    OFFER DATE can legitimately be outside the file's reporting period, and
    may contain source typos (e.g. 2014). A reporting period is defined by
    the operational `month` assigned in the pipeline/file, not an outlier.
    """
    col = _find_column(frame, MONTH_COLUMNS)
    if col is None:
        return "—", "Kolom bulan operasional tidak tersedia"

    indonesian_months = {
        "januari": 1, "februari": 2, "maret": 3, "april": 4,
        "mei": 5, "juni": 6, "juli": 7, "agustus": 8,
        "september": 9, "oktober": 10, "november": 11, "desember": 12,
    }

    def parse_month(value: object) -> tuple[int, int] | None:
        if value is None or pd.isna(value):
            return None
        if isinstance(value, (pd.Timestamp, datetime, date)):
            return int(value.year), int(value.month)
        txt = str(value).strip().lower()
        match = re.search(r"(?<!\d)(20\d{2})[-_/ .]?(0?[1-9]|1[0-2])(?=$|[-_/ .])", txt)
        if match:
            return int(match.group(1)), int(match.group(2))
        match = re.search(r"(januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember)\s+(20\d{2})", txt)
        if match:
            return int(match.group(2)), indonesian_months[match.group(1)]
        return None

    months = sorted({parsed for v in frame[col].tolist() if (parsed := parse_month(v))})
    if not months:
        return "—", "Bulan operasional tidak dapat dibaca"
    first, last = months[0], months[-1]
    if first == last:
        value = f"{MONTHS[first[1]-1]} {first[0]}"
    elif first[0] == last[0]:
        value = f"{MONTHS[first[1]-1]}–{MONTHS[last[1]-1]} {first[0]}"
    else:
        value = f"{MONTHS[first[1]-1]} {first[0]} – {MONTHS[last[1]-1]} {last[0]}"
    return value, "Berdasarkan bulan operasional dataset"


def _audit(frame: pd.DataFrame) -> dict:
    """Jumlah RECORD yang terkena masalah, bukan total sel yang kosong."""
    total = len(frame)
    fac = _find_column(frame, FAC_COLUMNS)
    admin = _find_column(frame, ADMIN_COLUMNS)
    cob = _find_column(frame, COB_COLUMNS)
    class_col = _find_column(frame, CLASS_COLUMNS)
    entry = _find_column(frame, ENTRY_COLUMNS)
    date_col = _find_column(frame, EMAIL_DATE_COLUMNS)

    critical_cols = list(dict.fromkeys(c for c in (fac, admin, cob, class_col, entry) if c))
    missing = (pd.concat([_is_blank(frame[c]) for c in critical_cols], axis=1).any(axis=1)
               if critical_cols else pd.Series(False, index=frame.index))

    duplicate = pd.Series(False, index=frame.index)
    unique = None
    if fac is not None:
        codes = frame[fac].astype("string").str.strip()
        has_code = ~_is_blank(frame[fac])
        duplicate = (codes.duplicated(keep=False) & has_code).fillna(False)
        unique = int(codes.loc[has_code].nunique(dropna=True))

    valid_entry = _valid_entry(frame, entry)
    invalid = (~valid_entry) if entry is not None else pd.Series(False, index=frame.index)

    return {
        "total": total,
        "columns": len(frame.columns),
        "fac_col": fac,
        "unique_fac": unique,
        "admin_col": admin,
        "cob_col": cob,
        "date_col": date_col,
        "dates": _date_series(frame, date_col),
        "entry_col": entry,
        "missing": int(missing.sum()),
        "duplicates": int(duplicate.sum()),
        "invalid_entry": int(invalid.sum()) if entry is not None else None,
        "critical": critical_cols,
    }


# -----------------------------------------------------------------------------
# DATA TABLE: serialize typed cells, then render in isolated HTML iframe.
# -----------------------------------------------------------------------------
LABELS = {
    "faccode": "FAC Code", "emaildate": "Date Email", "dateemail": "Date Email",
    "startwf": "Start WF", "endwf": "End WF", "businessgroup": "Business Group",
    "class": "CLASS", "entrytimehours": "Entry Time (jam)",
    "tsiidr": "TSI (IDR)", "tsi": "TSI", "totsi": "Total SI",
    "operationalweek": "Minggu", "entryvalid": "Entry Valid",
    "currency": "Currency", "curr": "Currency", "month": "Bulan",
    "nesstatus": "NES Status",
    "underwriter": "Underwriter", "admin": "Admin", "cob": "COB",
}


def _col_type(frame: pd.DataFrame, column: str) -> str:
    if pd.api.types.is_datetime64_any_dtype(frame[column]):
        return "date"
    if pd.api.types.is_numeric_dtype(frame[column]) and not pd.api.types.is_bool_dtype(frame[column]):
        return "number"
    if _norm(column) in {"offerdate", "dateemail", "startwf", "endwf", "createdat",
                         "replyemail", "startdecision"}:
        return "date"
    return "text"


def _raw(value: object) -> object:
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if isinstance(value, (np.integer, int)) and not isinstance(value, (bool, np.bool_)):
        return int(value)
    if isinstance(value, (np.floating, float, Decimal)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (list, dict, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)
    if isinstance(value, str):
        return value
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return str(value)


def _safe_json(data: object) -> str:
    return (json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            .replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026").replace("\u2028", "\\u2028")
            .replace("\u2029", "\\u2029"))


def _table_payload(frame: pd.DataFrame, stats: dict) -> tuple[list[dict], list[list[object]], dict]:
    """Tabel detail berisi variabel yang digunakan Page 1–6 saja.

    Baris tidak dikurangi. Field yang tidak tersedia dilewati tanpa
    mengarang nilainya. TSI mentah tidak pernah dilabeli IDR.
    """
    fac = _find_column(frame, FAC_COLUMNS)
    email_date_col = _find_column(frame, EMAIL_DATE_COLUMNS)
    start_wf_col = _find_column(frame, START_WF_COLUMNS)
    month = _find_column(frame, MONTH_COLUMNS)
    week = _find_column(frame, WEEK_COLUMNS)
    admin = _find_column(frame, ADMIN_COLUMNS)
    group = _find_column(frame, GROUP_COLUMNS)
    cob = _find_column(frame, COB_COLUMNS)
    class_col = _find_column(frame, CLASS_COLUMNS)
    entry = stats["entry_col"]

    tsi = _find_column(frame, TSI_IDR_COLUMNS)
    if tsi is None and _find_column(frame, ("tsi_conversion_valid",)) is not None:
        # Fallback yang sama dengan Page 5: total_si hanya dapat disebut IDR
        # jika pipeline menyertakan flag hasil konversi.
        tsi = _find_column(frame, ("total_si",))

    metadata = [{"name": "No", "key": "__no", "kind": "number", "decimals": 0}]

    def add(name: str, col: str | None, kind: str = "text", decimals: int = 2):
        if col is None:
            return
        metadata.append({"name": name, "key": col, "kind": kind, "decimals": decimals})

    add("FAC Code" if fac is not None and _norm(fac) not in
        {"offerid", "nooffer", "quotationno", "noquotation", "referenceno"}
        else "Offer ID", fac)
    add("WF ID", _find_column(frame, ("offer_id", "WF ID", "wf_id")))
    add("Date Email", email_date_col, "date")
    add("Start WF", start_wf_col, "date")
    if month is not None or week is not None:
        metadata.append({"name": "Periode", "key": "__period", "kind": "text", "decimals": 0})
    add("Admin", admin)
    add("Business Group", group)
    add("COB", cob)
    add("CLASS", class_col)
    if tsi is not None:
        metadata.append({"name": "TSI (IDR)", "key": "__tsi_idr", "kind": "number", "decimals": 0})
    add("Entry Time (jam)", entry, "number")
    metadata.append({"name": "NES Status", "key": "__nes_status", "kind": "status", "decimals": 0})

    def periods() -> list[str | None]:
        if month is None and week is None:
            return [None] * len(frame)
        mvals = frame[month].tolist() if month is not None else [None] * len(frame)
        wvals = frame[week].tolist() if week is not None else [None] * len(frame)
        result = []
        for m, w in zip(mvals, wvals):
            mtext = "" if pd.isna(m) else str(m).strip()
            if mtext and isinstance(m, (pd.Timestamp, datetime, date)):
                mtext = m.strftime("%Y-%m")
            if not mtext or mtext.lower() in {"nan", "none", "null"}:
                mtext = ""
            wtext = ""
            if pd.notna(w):
                try:
                    number = float(w)
                    wtext = f"W{int(number)}" if math.isfinite(number) and number.is_integer() else f"W{w}"
                except (TypeError, ValueError):
                    wtext = f"W{str(w).strip()}" if str(w).strip() else ""
            result.append(" · ".join(v for v in (mtext, wtext) if v) or None)
        return result

    period_vals = periods()
    status_vals = _status(frame, entry).tolist()
    tsi_vals = [None] * len(frame)
    if tsi is not None:
        tsi_num = pd.to_numeric(frame[tsi], errors="coerce")
        valid_tsi = tsi_num.notna() & np.isfinite(tsi_num) & tsi_num.gt(0)
        for flag in ("tsi_conversion_valid", "tsi_valid", "tsi_idr_valid"):
            fcol = _find_column(frame, (flag,))
            if fcol is not None:
                raw = frame[fcol]
                flag_bool = (raw.fillna(False).astype(bool) if pd.api.types.is_bool_dtype(raw)
                             else raw.astype("string").str.strip().str.lower().isin(
                                 ["true", "1", "yes", "y", "ya", "valid"]))
                valid_tsi &= flag_bool
        tsi_vals = tsi_num.where(valid_tsi).tolist()

    rows = []
    for i, source in enumerate(frame.to_dict(orient="records")):
        row = []
        for col in metadata:
            key = col["key"]
            if key == "__no":
                value = i + 1
            elif key == "__period":
                value = period_vals[i]
            elif key == "__tsi_idr":
                value = tsi_vals[i]
            elif key == "__nes_status":
                value = status_vals[i]
            else:
                value = source.get(key)
            row.append(_raw(value))
        rows.append(row)

    def idx(key: str | None) -> int:
        return next((i for i, c in enumerate(metadata) if c["key"] == key), -1)

    indices = {
        "admin": idx(admin), "cob": idx(cob), "date": idx(email_date_col),
        "start_wf": idx(start_wf_col),
        "entry": idx(entry), "fac": idx(fac),
        "critical": [i for i, c in enumerate(metadata) if c["key"] in stats["critical"]],
        "status": idx("__nes_status"),
    }
    return metadata, rows, indices


def _table_html(columns: list[dict], rows: list[list[object]], indices: dict) -> str:
    # Text is always rendered with textContent (not innerHTML) in JavaScript.
    template = r'''<!doctype html><html lang="id"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<style>
*{box-sizing:border-box}html,body{margin:0;padding:0;background:transparent;
 font-family:Inter,'Segoe UI',Arial,sans-serif;color:#14294F;font-size:13px}
.toolbar{display:grid;grid-template-columns:minmax(0,1fr);gap:9px;margin:3px 0 12px;align-items:center}
.toolbar-actions{grid-column:1/-1;display:flex;justify-content:flex-end;gap:9px;
 align-items:center;flex-wrap:wrap}
.scope-note{margin-right:auto;color:#5D7694;font-size:13px;font-weight:650}
input,select,button{font-family:inherit;font-size:15px;border-radius:8px;
 border:1px solid #BED4EC;background:#fff;color:#153E74;min-height:44px;padding:10px 13px}
input[type=search]{width:100%;min-width:0}
select{width:100%;min-width:0;cursor:pointer}
button{cursor:pointer;font-weight:750;background:#F1F7FF;white-space:nowrap}
button:hover{background:#DDEBFC}
button:disabled{opacity:.4;cursor:default}
button.primary{background:#103660;color:white;border-color:#0752A4}
button.primary:hover{background:#0752A4}
.columns{position:relative;display:inline-flex;align-items:center}
.columns details{position:relative}
.columns summary{list-style:none;cursor:pointer;border:1px solid #BED4EC;border-radius:7px;
 padding:8px 10px;background:#F1F7FF;color:#153E74;font-weight:750;white-space:nowrap}
.columns summary::-webkit-details-marker{display:none}
.col-pop{position:absolute;top:38px;right:0;z-index:10;width:245px;max-height:320px;
 overflow:auto;background:#fff;border:1px solid #BFD7F1;box-shadow:0 6px 22px #193D6A30;
 border-radius:9px;padding:9px}
.col-pop label{display:flex;gap:7px;align-items:center;padding:5px 2px;
 font-size:11px;color:#1B365F;cursor:pointer}
.col-pop input{min-height:auto;margin:0}
.col-pop button{min-height:27px;padding:3px 7px;margin:0 4px 7px 0}
.table-scroll{height:auto;overflow:auto;max-height:560px;border:1px solid #C4D8EF;border-radius:9px;
 scrollbar-width:thin;background:white}
table{border-collapse:separate;border-spacing:0;min-width:max-content;width:100%;
 color:#152B52;font-size:15px}
thead th{position:sticky;top:0;z-index:2;padding:15px 14px;min-width:100px;
 background:#103660;color:white;border-right:1px solid #5582B0;
 text-align:center;white-space:nowrap;font-size:14px;cursor:pointer;user-select:none}
thead th:first-child{left:0;z-index:4;min-width:45px;width:45px}
tbody td{padding:12px 12px;min-width:100px;text-align:center;white-space:nowrap;
 border-right:1px solid #E0E9F4;border-bottom:1px solid #E0E9F4;font-weight:500}
tbody tr:nth-child(even) td{background:#F0F6FF}
tbody tr:nth-child(odd) td{background:white}
tbody td:first-child{position:sticky;left:0;z-index:1;font-weight:850;
 min-width:45px;width:45px;background:#F4F8FF}
tbody tr:nth-child(even) td:first-child{background:#E7F1FF}
tbody td.align-left{text-align:left}
tbody td.num{text-align:right;font-variant-numeric:tabular-nums}
tbody td.ok-time{background:#DDF5E4!important;color:#07673A;font-weight:850}
tbody td.late-time{background:#FFE2E7!important;color:#C5283B;font-weight:850}
.badge{display:inline-block;border-radius:12px;padding:5px 9px;font-size:13px;font-weight:750;
 white-space:nowrap;line-height:1.2}
.badge.ok{background:#D9F5E4;color:#087039}
.badge.late{background:#FFE0E6;color:#B92539}
.badge.na{background:#E8EDF3;color:#5B6F84}
.empty{padding:45px!important;text-align:center!important;color:#62768F}
.footer{display:flex;justify-content:space-between;align-items:center;gap:10px;
 flex-wrap:wrap;margin:16px 0 0;font-size:14px;color:#4C6784}
.footer .pager{display:flex;align-items:center;gap:7px}
.footer select{width:72px;min-height:32px;padding:4px}
.footer button{min-height:38px;padding:7px 12px}
.note{color:#657E99;font-size:12px;line-height:1.45;margin-top:12px}
@media(max-width:740px){.toolbar{grid-template-columns:1fr}
 .toolbar input[type=search]{grid-column:1/-1}
 .toolbar-actions{justify-content:flex-start}
}
@media(max-width:440px){.toolbar{grid-template-columns:1fr}
 .toolbar input[type=search]{grid-column:auto}}

</style></head><body>
<div class="toolbar">
 <input id="search" type="search" placeholder="Cari FAC Code, WF ID, Admin, NES Status, Business Group, atau lainnya..." aria-label="Cari variabel tabel"/>
 <div class="toolbar-actions" style="grid-row:1">
  <span class="scope-note">Periode &amp; Business Group: Filter Global di atas</span>
  <div class="columns"><details id="colMenu"><summary id="colSummary">Kolom ▾</summary>
   <div class="col-pop"><button id="allCols" type="button">Semua Kolom</button>
    <button id="coreCols" type="button">Kolom Utama</button><div id="colOptions"></div>
   </div></details></div>
  <button id="reset" type="button">Reset Pencarian</button>
  <button id="export" type="button" class="primary">⬇ Ekspor Hasil Pencarian (CSV)</button>
 </div>
</div>
<div class="table-scroll" id="scroll"><table aria-label="NES Dataset — Selected Variables">
<thead><tr id="head"></tr></thead><tbody id="body"></tbody></table></div>
<div class="footer"><span id="summary"></span>
 </div>
<div class="note">Klik judul kolom untuk sorting • Geser tabel secara vertikal atau horizontal • Unduhan CSV berisi semua baris hasil pencarian dan kolom yang sedang ditampilkan.</div>
<script>
'use strict';
const COLS=__COLS__, ROWS=__ROWS__, IDX=__IDX__;
const el=id=>document.getElementById(id);
const collator=new Intl.Collator('id',{numeric:true,sensitivity:'base'});
const fmtInt=new Intl.NumberFormat('id-ID',{maximumFractionDigits:0});
const fmtNum=new Intl.NumberFormat('id-ID',{maximumFractionDigits:2});
const TARGET=__TARGET__;
const low=v=>String(v??'').toLocaleLowerCase('id-ID');
const shown=new Set(COLS.map((_,i)=>i));
let sortCol=-1,sortDesc=false;

function format(value,i){
 if(value===null||value===undefined||value==='')return '—';
 const col=COLS[i];
 if(col.kind==='date'){
  const s=String(value),m=s.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if(m){const dt=`${m[3]}/${m[2]}/${m[1]}`;
   const time=s.match(/T(\d{2}):(\d{2})/);
   return time?dt+' '+time[1]+':'+time[2]:dt;}
 }
 if(col.kind==='number'&&Number.isFinite(Number(value))){
  const decimals=col.decimals;
  return new Intl.NumberFormat('id-ID',{minimumFractionDigits:i===IDX.entry?2:0,
   maximumFractionDigits:decimals}).format(Number(value));
 }
 if(typeof value==='boolean')return value?'Ya':'Tidak';
 return String(value);
}
const colOptions=el('colOptions');
COLS.forEach((c,i)=>{const label=document.createElement('label');
 const input=document.createElement('input');input.type='checkbox';input.checked=true;
 input.dataset.idx=String(i);input.addEventListener('change',()=>{
  if(input.checked)shown.add(i);else if(shown.size>1)shown.delete(i);
  else input.checked=true;render();});
 label.append(input,document.createTextNode(c.name));colOptions.appendChild(label);});
function syncCols(){for(const c of colOptions.querySelectorAll('input'))
 c.checked=shown.has(Number(c.dataset.idx));}
el('allCols').addEventListener('click',()=>{COLS.forEach((_,i)=>shown.add(i));syncCols();render();});
el('coreCols').addEventListener('click',()=>{
 shown.clear();COLS.forEach((c,i)=>{if(i===0||i<=5||c.kind==='status')shown.add(i);});
 syncCols();render();});
function cmp(a,b,i){
 const x=a.row[i],y=b.row[i],missing=v=>v===null||v===undefined||v==='';
 if(missing(x)&&missing(y))return a.idx-b.idx;
 if(missing(x))return 1;if(missing(y))return -1;
 let v=0;
 if(COLS[i].kind==='number')v=Number(x)-Number(y);
 else if(COLS[i].kind==='date')v=collator.compare(String(x),String(y));
 else v=collator.compare(String(x),String(y));
 return (sortDesc?-v:v)||(a.idx-b.idx);
}
function selected(){
 const q=low(el('search').value.trim());
 const out=[];
 for(let i=0;i<ROWS.length;i++){
  const row=ROWS[i];
  if(q){
   const exactStatus=['sesuai nes','tidak sesuai nes'].includes(q);
   if(exactStatus ? low(row[IDX.status])!==q : !row.some((v,j)=>low(v).includes(q)||low(format(v,j)).includes(q)))continue;
  }
  out.push({row,idx:i});
 }
 if(sortCol>=0)out.sort((a,b)=>cmp(a,b,sortCol));
 return out;
}
function tdFor(value,i,row){
 const td=document.createElement('td');
 const col=COLS[i];if(col.kind==='number')td.classList.add('num');
 if(col.kind==='text'&&i!==0)td.classList.add('align-left');
 const label=format(value,i);
 if(col.kind==='status'){
  const span=document.createElement('span');
  span.className='badge '+(value==='Sesuai NES'?'ok':value==='Tidak Sesuai NES'?'late':'na');
  span.textContent=label;td.appendChild(span);
 }else{td.textContent=label;

 }
 td.title=i===IDX.entry&&value!==null&&value!==''&&Number.isFinite(Number(value))
  ? 'Durasi presisi: '+String(value)+' jam (status NES berdasarkan durasi sebelum pembulatan)'
  : label;return td;
}
function render(){
 const vis=[...shown].sort((a,b)=>a-b);
 const head=el('head');head.replaceChildren();
 for(const i of vis){const th=document.createElement('th');th.tabIndex=0;
  th.setAttribute('role','button');th.setAttribute('aria-label','Urutkan '+COLS[i].name);
  th.textContent=COLS[i].name+(sortCol===i?(sortDesc?' ▼':' ▲'):' ⇅');
  const sort=()=>{if(sortCol===i)sortDesc=!sortDesc;
   else{sortCol=i;sortDesc=COLS[i].kind==='number';}render();};
  th.addEventListener('click',sort);th.addEventListener('keydown',e=>{
   if(e.key==='Enter'||e.key===' '){e.preventDefault();sort();}});
  head.appendChild(th);
 }
 const rows=selected(), chunk=rows;
 const body=el('body');body.replaceChildren();const fragment=document.createDocumentFragment();
 if(!chunk.length){const tr=document.createElement('tr'),td=document.createElement('td');
  td.colSpan=vis.length;td.className='empty';td.textContent='Tidak ada data sesuai filter.';
  tr.appendChild(td);fragment.appendChild(tr);}
 for(let j=0;j<chunk.length;j++){const item=chunk[j],tr=document.createElement('tr');
  for(const i of vis){const value=COLS[i].key==='__no'?j+1:item.row[i];
   tr.appendChild(tdFor(value,i,item.row));}fragment.appendChild(tr);}
 body.appendChild(fragment);
 const first=rows.length?1:0,last=rows.length;
 el('summary').textContent=`Menampilkan ${fmtInt.format(first)}–${fmtInt.format(last)} dari ${fmtInt.format(rows.length)} record`;
 el('colSummary').textContent=`Pilih Kolom (${shown.size}/${COLS.length}) ▾`;
}
let searchTimer; el('search').addEventListener('input',()=>{clearTimeout(searchTimer);searchTimer=setTimeout(render,150);});
el('reset').addEventListener('click',()=>{
 el('search').value='';
 sortCol=-1;sortDesc=false;render();
});
function csvCell(v){
 let s=v===null||v===undefined?'':String(v);
 // Hindari formula injection saat dibuka oleh aplikasi spreadsheet.
 if(/^[\s]*[=+@\-]/.test(s)&&!/^\s*-?\d+(\.\d+)?$/.test(s))s="'"+s;
 return '"'+s.replaceAll('"','""')+'"';
}
el('export').addEventListener('click',()=>{
 const rows=selected();
 const vis=[...shown].sort((a,b)=>a-b);
 const csv=[vis.map(i=>csvCell(COLS[i].name)).join(',')];
 for(let j=0;j<rows.length;j++){
  const item=rows[j];csv.push(vis.map(i=>csvCell(COLS[i].key==='__no'?j+1:item.row[i])).join(','));
 }
 const blob=new Blob(['\uFEFF',csv.join('\r\n')],{type:'text/csv;charset=utf-8;'});
 const url=URL.createObjectURL(blob),a=document.createElement('a');
 a.href=url;a.download='NES_Data_Explorer_Hasil_Filter.csv';
 document.body.appendChild(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
});
render();
</script></body></html>'''
    return (template.replace("__COLS__", _safe_json(columns))
            .replace("__ROWS__", _safe_json(rows))
            .replace("__IDX__", _safe_json(indices))
            .replace("__TARGET__", _safe_json(TARGET)))


def _full_csv(frame: pd.DataFrame) -> bytes:
    """Unduhan fallback Streamlit untuk seluruh record hasil filter global."""
    return frame.to_csv(index=False).encode("utf-8-sig")


# -----------------------------------------------------------------------------
# ENTRYPOINT
# -----------------------------------------------------------------------------
def _coverage_metrics(frame: pd.DataFrame) -> list[tuple[str, int | None, str]]:
    """Reuse actual inclusion rules of Pages 5–6; no hard-coded counts."""
    try:
        prepared_admin, _ = admin_view._prepare(frame)
        admin_count = len(prepared_admin)
    except ValueError:
        admin_count = None
    try:
        prepared_tsi = tsi_view._prepare(frame)
        tsi_count = int(prepared_tsi["_tsi_valid"].sum())
    except ValueError:
        tsi_count = None
    entry = _find_column(frame, ENTRY_COLUMNS)
    nes_count = int(_valid_entry(frame, entry).sum()) if entry is not None else None
    return [("Analisis per Admin", admin_count, "Identitas Admin tersedia"),
            ("Analisis TSI", tsi_count, "TSI IDR positif dan valid"),
            ("Analisis Kinerja NES", nes_count, "Entry Time valid")]


def render() -> None:
    st.markdown(PAGE_CSS, unsafe_allow_html=True)
    bundle = st.session_state.get("nes_bundle")
    if bundle is None:
        st.error("Data NES belum dimuat. Jalankan dashboard melalui app.py.")
        return
    offers = bundle.offers
    if not isinstance(offers, pd.DataFrame):
        st.error("Format bundle.offers tidak sesuai (harus pandas DataFrame).")
        return

    filters = st.session_state.get("nes_filters") or {
        "months": None, "weeks": None, "groups": None,
    }
    frame = filter_offers(offers, filters).copy().reset_index(drop=True)
    if frame.empty:
        empty_state()
        return

    stats = _audit(frame)
    metadata, rows, indices = _table_payload(frame, stats)
    coverage, coverage_note = _operational_coverage(frame)
    kpis = [
        ("database", "Total Records", _int(stats["total"]), "Jumlah penawaran pada filter global (termasuk FAC Code berulang)"),
        ("layers", "Total Columns", _int(stats["columns"]),
         "Jumlah seluruh kolom terintegrasi, bukan hanya kolom tampilan"),
        ("calendar", "Date Coverage", coverage, coverage_note),
        ("file", "Unique FAC Code",
         _int(stats["unique_fac"]) if stats["unique_fac"] is not None else "—",
         "FAC Code unik, tidak termasuk nilai kosong" if stats["fac_col"] else "Kolom FAC Code tidak tersedia"),
    ]
    st.markdown('<div class="nes-exp-grid">' + "".join(_kpi(*v) for v in kpis) + "</div>", unsafe_allow_html=True)
    with st.container(key="nes_exp_table_card"):
        st.markdown(_heading("table", "Offer-Level Data",
                    "Daftar penawaran dengan atribut utama dan hasil pengolahan."),
                    unsafe_allow_html=True)
        components.html(_table_html(metadata, rows, indices), height=720, scrolling=True)
        st.download_button(
            "⬇ Unduh Dataset Terintegrasi (CSV) — filter global",
            data=_full_csv(frame), file_name="NES_Dataset_Filter_Global.csv",
            mime="text/csv", key="nes_exp_full_download", width="stretch",
        )
    with st.container(key="nes_exp_legend_card"):
        intro = _heading("info", "Data Coverage & Limitations", "Ketersediaan data untuk analisis pada filter global, bukan ukuran kualitas keseluruhan.")
        parts = ['<div class="nes-exp-coverage"><div class="nes-exp-coverage-intro">' + intro + '</div>']
        for icon, (label, count, detail) in zip(("file", "layers", "calendar"), _coverage_metrics(frame)):
            value = _pct(count, len(frame)) if count is not None else "—"
            ratio = f"{_int(count)} dari {_int(len(frame))} observasi" if count is not None else "Cakupan tidak tersedia"
            parts.append(f'<div class="nes-exp-coverage-item"><div class="nes-exp-coverage-label">{_svg(icon)}{escape(label)}</div><div class="nes-exp-coverage-value">{escape(value)}</div><div class="nes-exp-coverage-detail">{escape(ratio)}<br>{escape(detail)}</div></div>')
        parts.append('<div class="nes-exp-coverage-note"><b>Catatan:</b> Sebagian observasi tidak digunakan pada analisis tertentu karena keterbatasan kelengkapan data.</div></div>')
        st.markdown("".join(parts), unsafe_allow_html=True)
    
