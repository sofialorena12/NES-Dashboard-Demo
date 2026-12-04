"""Hitung Entry Time dalam jam operasional NES (berdasarkan v3.9)."""

from __future__ import annotations

import csv
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pandas as pd

from nes.settings import (
    BUSINESS_END_HOUR, BUSINESS_START_HOUR, HOLIDAY_FILE, LUNCH_END_HOUR,
    LUNCH_START_HOUR, RAMADAN_END_HOUR, RAMADAN_FILE,
    SOURCE_HOLIDAYS_2025, SOURCE_RAMADAN_PERIODS,
)


def load_calendar(holiday_file: Path = HOLIDAY_FILE,
                  ramadan_file: Path = RAMADAN_FILE) -> tuple[set[date], tuple[tuple[date, date], ...]]:
    """Tambahan CSV digabung dengan kalender awal v3.9, tidak menimpanya."""
    holidays = set(SOURCE_HOLIDAYS_2025)
    ramadan = list(SOURCE_RAMADAN_PERIODS)
    if holiday_file.exists():
        with holiday_file.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                if (raw := (row.get("date") or "").strip()):
                    holidays.add(date.fromisoformat(raw))
    if ramadan_file.exists():
        with ramadan_file.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                first = (row.get("start_date") or "").strip()
                last = (row.get("end_date") or "").strip()
                if first and last:
                    ramadan.append((date.fromisoformat(first), date.fromisoformat(last)))
    return holidays, tuple(ramadan)


def business_hours_between(start: object, end: object,
                           holidays: set[date],
                           ramadan: tuple[tuple[date, date], ...]) -> float:
    """Overlap dengan 08–12 & 13–16, Ramadan s.d. 15; 0 jam tetap valid.

    Tidak menggunakan ADMIN RESPONSE TIME asli. Hari Sabtu/Minggu dan libur
    perusahaan diabaikan; interval rusak/panjang >366 hari perlu review.
    """
    if pd.isna(start) or pd.isna(end):
        return float("nan")
    try:
        s, e = pd.Timestamp(start).to_pydatetime(), pd.Timestamp(end).to_pydatetime()
    except (TypeError, ValueError, OverflowError):
        return float("nan")
    if e < s or (e - s) > timedelta(days=366):
        return float("nan")
    if e == s:
        return 0.0

    seconds = 0.0
    day = s.date()
    while day <= e.date():
        if day.weekday() < 5 and day not in holidays:
            cutoff = RAMADAN_END_HOUR if any(a <= day <= b for a, b in ramadan) else BUSINESS_END_HOUR
            for hour_start, hour_end in (
                (BUSINESS_START_HOUR, LUNCH_START_HOUR), (LUNCH_END_HOUR, cutoff)
            ):
                left = max(s, datetime.combine(day, time(hour_start)))
                right = min(e, datetime.combine(day, time(hour_end)))
                if right > left:
                    seconds += (right - left).total_seconds()
        day += timedelta(days=1)
    return seconds / 3600.0
