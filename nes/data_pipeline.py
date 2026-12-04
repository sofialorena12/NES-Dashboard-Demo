"""Auto-load Excel sumber per minggu dan normalisasi offer-level.

Tidak pernah menghapus baris karena FAC CODE berulang. Seluruh KPI dihitung
dari data olahan ini, dan bukan dari nilai historis hardcoded.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from nes.business_time import business_hours_between, load_calendar
from nes.settings import (
    HOLIDAY_FILE, RAMADAN_FILE, CALENDAR_VERIFIED_YEARS, COB_CLASS_MAPPING, COB_CLASS_OVERRIDES,
    KNOWN_COB_CLASS_PAIRS,
    GROUP_ORDER, MONTH_ID, MONTH_SHORT, RAW_DIR, REQUIRED_SOURCE_COLUMNS,
)


@dataclass
class DataBundle:
    offers: pd.DataFrame
    file_log: pd.DataFrame
    warnings: list[str]
    demo: bool
    conflicts: list | None = None


def normalize_text(value: object) -> str:
    if pd.isna(value):
        return ""
    return " ".join(str(value).upper().strip().split())


def map_business_group(cob: object, cls: object) -> str:
    c, k = normalize_text(cob), normalize_text(cls)
    if (c, k) in COB_CLASS_OVERRIDES:
        return COB_CLASS_OVERRIDES[(c, k)]
    if k == "CECCR":
        k = "CECR"
    if k == "PERFORMANCEBOND":
        k = "PERFORMANCE BOND"
    if not c or not k or k not in KNOWN_COB_CLASS_PAIRS.get(c, ()):
        return "Perlu Review"
    for group, classes in COB_CLASS_MAPPING.items():
        if k in classes:
            return group
    return "Perlu Review"


def entry_band(value: object) -> str:
    if pd.isna(value) or float(value) < 0:
        return "Tidak Tersedia"
    if float(value) <= 1:
        return "≤1 jam"
    if float(value) <= 3:
        return ">1–3 jam"
    return ">3 jam"


def tsi_band(value: object) -> str:
    if pd.isna(value):
        return "TSI Perlu Review"
    f = float(value)
    if not np.isfinite(f) or f < 0:
        return "TSI Perlu Review"
    if f == 0:
        return "TSI Tidak Tersedia"
    for bound, label in (
        (1e9, "≤1 Miliar"), (10e9, ">1–10 Miliar"),
        (100e9, ">10–100 Miliar"), (1e12, ">100 Miliar–1 Triliun"),
    ):
        if f <= bound:
            return label
    return ">1 Triliun"


def parse_filename(path: Path) -> tuple[int, int, int] | None:
    # Format resmi: NES Adm Facultative RU_2025_Oktober_Minggu 1.xlsx
    m = re.search(r"(20\d{2})[_\s-]+([A-Za-z]+)[_\s-]+Minggu[_\s-]*(\d+)", path.stem, re.I)
    if m is None:
        return None
    month = MONTH_ID.get(m.group(2).lower())
    week = int(m.group(3))
    return (int(m.group(1)), month, week) if month and 1 <= week <= 6 else None


def folder_signature(path: Path = RAW_DIR) -> tuple[tuple[str, int, int], ...]:
    """Dipantau setiap 30 detik, juga saat user menjalankan aplikasi."""
    paths = list(path.glob("*")) if path.exists() else []
    paths = [p for p in paths if p.is_file() and p.suffix.lower()==".xlsx" and not p.name.startswith("~$")]
    paths += [HOLIDAY_FILE, RAMADAN_FILE, decision_path(path)]
    return tuple(sorted((str(p), p.stat().st_size, p.stat().st_mtime_ns) for p in paths if p.exists()))


def decision_path(raw_dir):
    return Path(raw_dir).parent.parent / "config" / "source_decisions.json"


def save_decision(raw_dir, period, hashes, candidates):
    path = decision_path(raw_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    decisions = json.loads(path.read_text()) if path.exists() else {}
    decisions[period] = sorted(hashes)
    decisions[period+":candidates"] = sorted(candidates)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8") as f:
        json.dump(decisions, f, indent=2)
        name = f.name
    os.replace(name, path)


def _outliers(values: pd.Series) -> pd.Series:
    """Penanda Z-score >3 atau IQR 3x; tidak menghapus baris."""
    mask = pd.Series(False, index=values.index)
    x = pd.to_numeric(values, errors="coerce").dropna()
    if len(x) < 3:
        return mask
    std = x.std()
    if pd.notna(std) and std > 0:
        mask.loc[x.index] |= ((x - x.mean()).abs() / std > 3).values
    q1, q3 = x.quantile(0.25), x.quantile(0.75)
    iqr = q3 - q1
    if pd.notna(iqr) and iqr > 0:
        mask.loc[x.index] |= ((x < q1 - 3 * iqr) | (x > q3 + 3 * iqr)).values
    return mask


def _read_source(path: Path, year: int, month: int, week: int) -> pd.DataFrame:
    frame = pd.read_excel(path, sheet_name=0, engine="openpyxl")
    frame.columns = [normalize_text(c) for c in frame.columns]
    frame = frame.dropna(axis=0, how="all").copy()
    if not len(frame):
        raise ValueError("Semua baris kosong")
    missing = [c for c in REQUIRED_SOURCE_COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError("Kolom wajib hilang: " + ", ".join(missing))
    frame["source_row"] = frame.index + 2
    frame["source_file"] = path.name
    frame["month"] = f"{year:04d}-{month:02d}"
    frame["year"] = year
    frame["operational_week"] = week
    return frame.reset_index(drop=True)


def process_raw_frame(raw: pd.DataFrame,
                      holidays: set, ramadan: tuple) -> pd.DataFrame:
    """Satu row sumber = satu offer; missing tetap dihitung sebagai offer."""
    df = raw.copy()
    for col in ("FAC CODE", "WF ID", "CEDANT", "COB", "CLASS", "ADMIN", "OFFER DATE",
                "TOTSI", "CURR RATE", "CURR", "ADMIN RESPONSE TIME", "DATE EMAIL", "START WF"):
        if col not in df:
            df[col] = np.nan
    df["fac_code"] = df["FAC CODE"].fillna("").astype(str)
    df["offer_id"] = df["WF ID"].fillna("").astype(str)
    df["cedant"] = df["CEDANT"].fillna("").astype(str)
    df["admin"] = df["ADMIN"].map(normalize_text)
    df["cob"] = df["COB"].map(normalize_text)
    df["class_name"] = df["CLASS"].map(normalize_text)
    df["business_group"] = [map_business_group(a, b) for a, b in zip(df["cob"], df["class_name"])]
    df["email_original"] = pd.to_datetime(df["DATE EMAIL"], errors="coerce")
    df["wf_original"] = pd.to_datetime(df["START WF"], errors="coerce")
    df["offer_date"] = pd.to_datetime(df["OFFER DATE"], errors="coerce")
    df["email_date"] = df["email_original"].copy()
    df["start_wf"] = df["wf_original"].copy()
    swap = df["email_date"].notna() & df["start_wf"].notna() & (df["start_wf"] < df["email_date"])
    df["dates_swapped"] = swap
    df.loc[swap, ["email_date", "start_wf"]] = df.loc[swap, ["start_wf", "email_date"]].to_numpy()
    df["entry_time_hours"] = [business_hours_between(start, end, holidays, ramadan)
                              for start, end in zip(df["email_date"], df["start_wf"])]
    df["entry_time_original"] = pd.to_numeric(df["ADMIN RESPONSE TIME"], errors="coerce")
    df["entry_valid"] = df["entry_time_hours"].notna() & (df["entry_time_hours"] >= 0)
    df["time_band"] = df["entry_time_hours"].apply(entry_band)
    df["compliant"] = df["entry_valid"] & (df["entry_time_hours"] <= 3)
    df["late"] = df["entry_valid"] & (df["entry_time_hours"] > 3)

    tsi = pd.to_numeric(df["TOTSI"], errors="coerce")
    rate = pd.to_numeric(df["CURR RATE"], errors="coerce")
    valid_conversion = tsi.notna() & rate.notna() & (tsi > 0) & (rate > 0) & np.isfinite(tsi) & np.isfinite(rate)
    df["tsi_idr"] = (tsi * rate).where(valid_conversion)
    df.loc[tsi.eq(0), "tsi_idr"] = 0.0
    df["tsi_band"] = df["tsi_idr"].apply(tsi_band)
    df["currency"] = df["CURR"].fillna("").astype(str)
    df["is_outlier"] = False
    return df


def _unverified_calendar_years(offers: pd.DataFrame) -> list[int]:
    """Suppress only the agreed historical January 2 crossover warning.

    This does not certify the calendar or change any duration calculation.
    """
    historical = (offers["month"].eq("2025-12")
                  & offers["email_date"].dt.normalize().eq(pd.Timestamp("2025-12-31"))
                  & offers["start_wf"].dt.normalize().eq(pd.Timestamp("2026-01-02")))
    years = set(offers["year"].dropna().astype(int))
    years.update(offers["email_date"].dropna().dt.year)
    years.update(offers.loc[~historical, "start_wf"].dropna().dt.year)
    return sorted(years - set(CALENDAR_VERIFIED_YEARS))


def load_from_folder(raw_dir: Path = RAW_DIR) -> DataBundle:
    """Baca semua .xlsx, catat masalah per-file, dan kembalikan offer-level data."""
    raw_dir = Path(raw_dir)
    paths = sorted(p for p in raw_dir.glob("*") if p.is_file() and p.suffix.lower()==".xlsx" and not p.name.startswith("~$"))
    if not paths:
        return DataBundle(make_demo_data(), pd.DataFrame(),
                          ["Belum ada Excel di data/raw/. Dashboard menggunakan data DEMO."], True)
    file_log, frames, warnings, seen_hashes = [], [], [], {}
    candidates, conflicts = {}, []
    try:
        decisions = json.loads(decision_path(raw_dir).read_text()) if decision_path(raw_dir).exists() else {}
        if not isinstance(decisions, dict): raise ValueError("Format keputusan tidak valid")
    except Exception as exc:
        return DataBundle(pd.DataFrame(), pd.DataFrame(), [f"Konfigurasi keputusan gagal dibaca: {exc}"], False)
    for path in paths:
        try:
            meta = parse_filename(path)
            if not meta:
                raise ValueError("Nama file harus menyebut tahun, bulan, dan Minggu N")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in seen_hashes:
                file_log.append({"File": path.name, "Status": "Lewati: duplikat file identik",
                                 "Baris": 0, "Keterangan": f"Sama dengan {seen_hashes[digest]}"})
                continue
            frame = _read_source(path, *meta)
            seen_hashes[digest] = path.name
            key = f"{meta[0]:04d}-{meta[1]:02d}-W{meta[2]}"
            candidates.setdefault(key, []).append((digest, path.name, frame))
        except Exception as exc:
            file_log.append({"File": path.name, "Status": "PERLU REVIEW",
                             "Baris": 0, "Keterangan": str(exc)[:240]})
            warnings.append(f"{path.name}: {exc}")
    for key, items in candidates.items():
        hashes = {x[0] for x in items}
        approved = set(decisions.get(key, []))
        ids = [x[2]["WF ID"].map(normalize_text) if "WF ID" in x[2] else pd.Series(dtype=str) for x in items]
        both_safe = all(len(v)==len(x[2]) and v.ne("").all() and v.is_unique for v,x in zip(ids,items)) and len(set().union(*(set(v) for v in ids))) == sum(map(len,ids))
        selected = hashes if len(items)==1 else (approved & hashes)
        if len(items)>1 and (approved != hashes and not (len(approved)==1 and approved <= hashes)):
            selected = set()
        if len(selected)>1 and not both_safe and len(items)>1: selected=set()
        # Record the candidate set separately so a new revision always needs confirmation.
        fingerprint = sorted(hashes)
        confirmed = decisions.get(key+":candidates") == fingerprint
        if len(items)==1 and not approved:
            save_decision(raw_dir, key, fingerprint, fingerprint)
        if len(items)==1 and approved and not approved.intersection(hashes):
            selected = set()
            conflicts.append({"period":key,"items":[(h,n,len(f)) for h,n,f in items],"both_safe":False,"hashes":fingerprint})
            warnings.append(f"Sumber revisi {key}: menunggu konfirmasi.")
        if len(items)>1 and (not confirmed or not selected):
            selected = (approved & hashes) if len(approved)==1 else set()
            conflicts.append({"period":key,"items":[(h,n,len(f)) for h,n,f in items],"both_safe":both_safe,"hashes":fingerprint})
            warnings.append(f"Konflik sumber {key}: menunggu konfirmasi.")
        for h,n,f in items:
            if h in selected:
                frames.append(f)
                file_log.append({"File":n,"Status":"Terbaca","Baris":len(f),"Keterangan":key})
            else:
                file_log.append({"File":n,"Status":"Ditahan","Baris":0,"Keterangan":key})
    if not frames:
        # Fail visibly. Data DEMO tidak dipakai ketika Excel ada tetapi gagal.
        return DataBundle(pd.DataFrame(), pd.DataFrame(file_log), warnings +
                          ["Tidak ada Excel valid; perbaiki nama atau struktur file."], False, conflicts)
    try:
        holidays, ramadan = load_calendar()
    except Exception as exc:
        return DataBundle(pd.DataFrame(), pd.DataFrame(file_log), warnings+[f"Kalender gagal dibaca: {exc}"], False, conflicts)
    offers = process_raw_frame(pd.concat(frames, ignore_index=True), holidays, ramadan)
    offers["is_outlier"] = _outliers(offers["entry_time_hours"])
    offers = offers.sort_values(["month", "operational_week", "email_date", "source_file", "source_row"],
                                na_position="last").reset_index(drop=True)
    unverified = _unverified_calendar_years(offers)
    if unverified:
        warnings.append("Kalender libur/cuti tahun " + ", ".join(map(str, unverified)) +
                        " belum diverifikasi lengkap. Lengkapi config/holidays.csv sebelum memakai KPI resmi.")
    unknown = int((offers["business_group"] == "Perlu Review").sum())
    if unknown:
        warnings.append(f"Ada {unknown} kombinasi COB/CLASS yang belum dikenali; offer tetap dihitung.")
    missing = int((~offers["entry_valid"]).sum())
    if missing:
        warnings.append(f"Ada {missing} offer tanpa Entry Time valid; tetap masuk Total Offer, keluar dari penyebut compliance.")
    swapped = int(offers["dates_swapped"].sum())
    if swapped:
        warnings.append(f"Tanggal DATE EMAIL / START WF ditukar pada {swapped} baris sesuai keputusan audit.")
    n_bad = sum(log["Status"] == "PERLU REVIEW" for log in file_log)
    if n_bad:
        warnings.append(f"Ada {n_bad} file gagal dibaca; hasil mungkin belum mencakup semua minggu.")
    return DataBundle(offers, pd.DataFrame(file_log), warnings, False, conflicts)


def make_demo_data() -> pd.DataFrame:
    """Demo deterministik 12 minggu. Semuanya ILUSTRASI, bukan data audit."""
    rng = np.random.default_rng(202511)
    months = (("2025-10", (220, 210, 230, 211), 1.65),
              ("2025-11", (215, 222, 205, 225), 2.05),
              ("2025-12", (218, 220, 219, 214), 1.55))
    data: list[dict] = []
    for month, totals, desired_mean in months:
        year, mon = [int(s) for s in month.split("-")]
        for week, count in enumerate(totals, 1):
            scores = np.clip(rng.gamma(2.1, desired_mean / 2.1, size=count), 0, 15)
            groups = rng.choice(GROUP_ORDER, size=count, p=[.35, .27, .22, .16])
            for i, (hours, group) in enumerate(zip(scores, groups)):
                hours = round(float(hours), 2)
                if i == 0 and week == 1:
                    hours = 0.0
                if i == 1 and week == 2:
                    hours = float("nan")
                day = min(28, (week - 1) * 7 + (i % 5) + 1)
                d = pd.Timestamp(year, mon, day, hour=9)
                data.append({"month": month, "year": year, "operational_week": week,
                             "email_date": d, "start_wf": d,
                             "entry_time_hours": hours, "business_group": group,
                             "class_name": "CONTOH", "cob": "DEMO", "cedant": "DEMO",
                             "admin": "DEMO", "fac_code": f"DEMO-{month}-{week}-{i}",
                             "offer_id": f"DEMO-{i}", "source_file": "SIMULASI",
                             "source_row": i + 1, "offer_date": pd.NaT,
                             "dates_swapped": False, "tsi_idr": np.nan,
                             "tsi_band": "TSI Tidak Tersedia", "currency": "IDR",
                             "entry_time_original": np.nan, "is_outlier": False})
    df = pd.DataFrame(data)
    df["entry_valid"] = df["entry_time_hours"].notna()
    df["time_band"] = df["entry_time_hours"].apply(entry_band)
    df["compliant"] = df["entry_valid"] & (df["entry_time_hours"] <= 3)
    df["late"] = df["entry_valid"] & (df["entry_time_hours"] > 3)
    df["is_outlier"] = _outliers(df["entry_time_hours"])
    return df
