"""Perhitungan bersama untuk seluruh halaman.

Jumlah penawaran = baris offer. Persentase kepatuhan memakai HANYA offer dengan
Entry Time valid. Nilai nol dan outlier yang valid tetap dihitung.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from nes.settings import GROUP_ORDER, MONTH_NAME, MONTH_SHORT, NES_TARGET_HOURS


def month_name(key: str, short: bool = False) -> str:
    try:
        year, month = map(int, key.split("-"))
    except (ValueError, AttributeError):
        return str(key)
    name = MONTH_SHORT[month] if short else MONTH_NAME[month]
    return f"{name} {year}"


def available_filters(offers: pd.DataFrame) -> dict:
    if offers.empty:
        return {"months": [], "weeks": [], "groups": []}
    groups = offers["business_group"].dropna().unique().tolist()
    return {
        "months": sorted(offers["month"].dropna().unique().tolist()),
        "weeks": sorted(int(w) for w in offers["operational_week"].dropna().unique()),
        "groups": [g for g in GROUP_ORDER if g in groups] + sorted(g for g in groups if g not in GROUP_ORDER),
    }


def filter_offers(offers: pd.DataFrame, selected: dict | None) -> pd.DataFrame:
    """None = Semua, [] = benar-benar tidak ada pilihan."""
    if offers.empty or not selected:
        return offers.copy()
    chosen = offers
    for field, column in (("months", "month"), ("weeks", "operational_week"),
                          ("groups", "business_group")):
        selection = selected.get(field)
        if selection is not None:
            chosen = chosen.loc[chosen[column].isin(selection)]
    return chosen.copy()


def summarize(offers: pd.DataFrame) -> dict:
    if offers.empty:
        return {"offers": 0, "valid": 0, "avg": float("nan"), "ok": 0,
                "late": 0, "compliance": float("nan"), "outliers": 0}
    valid = int(offers["entry_valid"].sum())
    ok = int(offers["compliant"].sum())
    late = int(offers["late"].sum())
    avg = float(offers.loc[offers["entry_valid"], "entry_time_hours"].mean()) if valid else float("nan")
    return {"offers": len(offers), "valid": valid, "avg": avg, "ok": ok,
            "late": late, "compliance": 100 * ok / valid if valid else float("nan"),
            "outliers": int(offers["is_outlier"].sum())}


def _group_summary(g: pd.DataFrame) -> dict:
    stat = summarize(g)
    return stat


def weekly_summary(offers: pd.DataFrame) -> pd.DataFrame:
    columns = ["month", "operational_week", "period", "date_range", "offers", "valid",
               "avg", "ok", "late", "compliance", "status", "outliers", "delta_avg"]
    if offers.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    for (month, week), g in offers.groupby(["month", "operational_week"], sort=True):
        stat = _group_summary(g)
        dates = g["email_date"].dropna()
        if dates.empty:
            date_range = "Tanggal tidak tersedia"
        else:
            start, end = dates.min(), dates.max()
            date_range = (f"{start.day}–{end.day} {MONTH_SHORT[end.month]} {end.year}"
                          if start.month == end.month else
                          f"{start.day} {MONTH_SHORT[start.month]} – {end.day} {MONTH_SHORT[end.month]} {end.year}")
        rows.append({"month": month, "operational_week": int(week),
                     "period": f"{month_name(month, short=True)} · W{week}",
                     "date_range": date_range,
                     **stat, "status": ("—" if pd.isna(stat["avg"]) else
                                         "Sesuai" if stat["avg"] <= NES_TARGET_HOURS else "Tidak Sesuai")})
    result = pd.DataFrame(rows).sort_values(["month", "operational_week"]).reset_index(drop=True)
    result["delta_avg"] = result["avg"].diff()
    for i in range(len(result)):
        if i == 0:
            result.loc[i, "delta_avg"] = np.nan
            continue
        a,b = result.iloc[i-1],result.iloc[i]
        consecutive = (a.month==b.month and b.operational_week==a.operational_week+1) or (pd.Period(b.month)-pd.Period(a.month)).n==1 and a.operational_week==4 and b.operational_week==1
        if not consecutive: result.loc[i,"delta_avg"]=np.nan
    return result[columns]


def monthly_summary(offers: pd.DataFrame) -> pd.DataFrame:
    if offers.empty:
        return pd.DataFrame(columns=["month", "period", "offers", "avg", "valid", "ok", "late", "compliance"])
    rows = []
    for month, g in offers.groupby("month", sort=True):
        rows.append({"month": month, "period": month_name(month), **summarize(g)})
    return pd.DataFrame(rows).sort_values("month").reset_index(drop=True)


def overview_trend(offers: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Page 1: otomatis mingguan jika hanya satu bulan, bulanan bila banyak bulan."""
    if offers["month"].nunique() <= 1:
        return weekly_summary(offers), "Minggu operasional"
    return monthly_summary(offers), "Bulan"


def group_summary(offers: pd.DataFrame) -> pd.DataFrame:
    if offers.empty:
        return pd.DataFrame(columns=["group", "offers", "valid", "avg", "ok", "late", "compliance"])
    rows = [{"group": group, **summarize(g)} for group, g in offers.groupby("business_group")]
    return pd.DataFrame(rows).sort_values(["avg", "group"], na_position="last").reset_index(drop=True)


def time_distribution(offers: pd.DataFrame) -> pd.DataFrame:
    labels = ("≤1 jam", ">1–3 jam", ">3 jam")
    valid = offers.loc[offers["entry_valid"]]
    count = valid["time_band"].value_counts()
    total = len(valid)
    return pd.DataFrame({"band": list(labels), "offers": [int(count.get(k, 0)) for k in labels],
                         "percentage": [100 * int(count.get(k, 0)) / total if total else 0.0
                                        for k in labels]})


def previous_period_comparison(all_offers: pd.DataFrame, filters: dict | None) -> dict | None:
    """Periode pembanding sama panjang; tidak mengarang data bulan yang hilang."""
    available = sorted(all_offers["month"].dropna().unique().tolist()) if not all_offers.empty else []
    if not available:
        return None
    chosen = filters.get("months") if filters else None
    current_months = available if chosen is None else sorted(chosen)
    if not current_months:
        return None
    period_start = pd.Period(current_months[0], freq="M")
    span = len(current_months)
    # Hanya untuk seleksi bulan berurutan; jika ada jeda, periode tidak comparable.
    if [str(period_start + i) for i in range(span)] != current_months:
        return None
    previous_months = [str(period_start - span + i) for i in range(span)]
    if not set(previous_months).issubset(available):
        return None
    weeks = (filters or {}).get("weeks")
    expected = set(weeks) if weeks is not None else {1,2,3,4}
    if not expected: return None
    for month in current_months + previous_months:
        coverage = set(all_offers.loc[all_offers["month"].eq(month), "operational_week"])
        if not expected.issubset(coverage) or (weeks is None and coverage != expected): return None
    base_filters = dict(filters or {})
    now_filters = {**base_filters, "months": current_months}
    prev_filters = {**base_filters, "months": previous_months}
    now = summarize(filter_offers(all_offers, now_filters))
    previous = summarize(filter_offers(all_offers, prev_filters))
    if previous["offers"] == 0:
        return None
    label = f"vs. {month_name(previous_months[0])}" if span == 1 else f"vs. {span} bulan sebelumnya"
    return {"current": now, "previous": previous, "label": label,
            "months": previous_months}


def weekly_insights(weekly: pd.DataFrame) -> list[dict]:
    if weekly.empty:
        return [{"title": "Belum ada data", "text": "Ubah filter agar data tersedia.", "tone": "info"}]
    valid = weekly.loc[weekly["valid"] > 0]
    if valid.empty:
        return [{"title": "Entry Time tidak tersedia", "text": "Tidak ada waktu valid dalam filter.", "tone": "warn"}]
    best = valid.loc[valid["compliance"].idxmax()]
    worst = valid.loc[valid["compliance"].idxmin()]
    changes = weekly["delta_avg"].dropna()
    if not changes.empty and changes.min() < 0:
        idx = changes.idxmin()
        improved = weekly.loc[idx]
        change = f"{improved['period']} turun {abs(changes.loc[idx]):.2f} jam dari minggu yang tampil sebelumnya."
    elif not changes.empty:
        change = "Belum ada penurunan rata-rata Entry Time pada minggu yang tampil."
    else:
        change = "Pilih lebih dari satu minggu untuk melihat perubahan Entry Time."
    return [
        {"title": "Kepatuhan Tertinggi", "text": f"{best['period']} mencapai {best['compliance']:.1f}% ({int(best['ok']):,} offer sesuai).", "tone": "info"},
        {"title": "Perubahan Entry Time", "text": change, "tone": "warn"},
        {"title": "Area Perhatian", "text": f"{worst['period']} memiliki kepatuhan terendah: {worst['compliance']:.1f}%; {int(worst['late']):,} offer >3 jam.", "tone": "danger"},
    ]
