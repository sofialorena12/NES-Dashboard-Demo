"""Konstanta bisnis dari NES Admin RU v3.9 dan keputusan audit pengguna."""

from __future__ import annotations

from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
HOLIDAY_FILE = BASE_DIR / "config" / "holidays.csv"
RAMADAN_FILE = BASE_DIR / "config" / "ramadan_periods.csv"

NES_TARGET_HOURS = 3.0
BUSINESS_START_HOUR = 8
LUNCH_START_HOUR = 12
LUNCH_END_HOUR = 13
BUSINESS_END_HOUR = 16
RAMADAN_END_HOUR = 15

MONTH_ID = {
    "januari": 1, "februari": 2, "maret": 3, "april": 4,
    "mei": 5, "juni": 6, "juli": 7, "agustus": 8,
    "september": 9, "oktober": 10, "november": 11, "desember": 12,
}
MONTH_NAME = {number: name.title() for name, number in MONTH_ID.items()}
MONTH_SHORT = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "Mei", 6: "Jun",
               7: "Jul", 8: "Agu", 9: "Sep", 10: "Okt", 11: "Nov", 12: "Des"}

GROUP_ORDER = ("NON MARINE", "MARINE", "CASUALTY", "ENGINEERING")
COLOR = {
    "navy": "#084780", "blue": "#1E5AA4", "teal": "#26AEB8",
    "amber": "#F5AF21", "red": "#E33A43", "gray": "#A5B5C9",
    "ink": "#163253", "grid": "#E7EDF5", "green": "#20845C",
}

# Mapping disalin dari v3.9 yang diaudit; bukan aturan bahwa semua COB dapat
# diabaikan. Kombinasi khusus dicek dahulu, sisanya memakai daftar CLASS.
COB_CLASS_MAPPING = {
    "ENGINEERING": ("EEI", "CAR", "CECR", "EAR", "MB"),
    "NON MARINE": ("MPAR", "FIRE", "IAR", "ON SHORE", "PAR"),
    "MARINE": (
        "AV.HULL", "AV.WAR", "AVIATION", "PA CREW", "BUILDER RISK", "CIT",
        "MARINE CARGO", "MARINE HULL", "CPM/CPE", "CPM", "CPE",
        "HEAVY EQUIPMENT", "MOTOR", "HE",
    ),
    "CASUALTY": (
        "ADVANCE P BOND", "CNT BG PRF BOND", "CUSTOMS BOND", "EXCISE BOND",
        "PERFORMANCE BOND", "CASH IN SAFE", "CASUALTY", "FIDELITY GUARAN",
        "HOLE IN ONE", "MONEY INSURANCE", "MOVEABLE PROPER", "CREDIT",
        "COMPREHENSIVE L", "DIRECTOR OFF", "PRODUCT LIAB", "PROF INDEMNITY",
        "PUBLIC LIAB", "PERSONAL ACCIDENT", "PA", "LIABILITY", "BOND",
    ),
}
COB_CLASS_OVERRIDES = {
    ("NON MARINE", "CECCR"): "ENGINEERING",
    ("BONDS", "PERFORMANCEBOND"): "CASUALTY",
    ("BONDS", "BID BOND"): "CASUALTY",
    ("CASUALTY", "CYBER INSURANCE"): "CASUALTY",
    ("BONDS", "CNT BG ADV BOND"): "CASUALTY",
    ("LIABILITY", "EMPLOYERS LIAB"): "CASUALTY",
    ("BONDS", "SUPPLY BOND"): "CASUALTY",
    ("MOTOR", "ELECTRIC VEHICLE"): "MARINE",
    ("BONDS", "CNT BG BIG BOND"): "CASUALTY",
    ("AVIATION", "AV.LIABILITY"): "MARINE",
    ("CREDIT", "EXPORT INS."): "CASUALTY",
    ("CASUALTY", "BILBOARD"): "CASUALTY",
    ("BONDS", "MAINTENANCEBOND"): "CASUALTY",
    ("BONDS", "CNT BG MNT BOND"): "CASUALTY",
}

# Kombinasi pasangan yang teramati dan sudah disepakati saat audit 12 file
# Oktober–Desember 2025. CLASS yang dikenali pada COB berbeda TIDAK otomatis
# lolos; pasangan baru diarahkan ke "Perlu Review" terlebih dahulu.
KNOWN_COB_CLASS_PAIRS = {
    "AVIATION": ("AV.HULL", "AV.LIABILITY", "AV.WAR", "AVIATION", "PA CREW"),
    "BONDS": (
        "ADVANCE P BOND", "BID BOND", "CNT BG ADV BOND", "CNT BG BIG BOND",
        "CNT BG MNT BOND", "CNT BG PRF BOND", "CUSTOMS BOND",
        "MAINTENANCEBOND", "PERFORMANCE BOND", "SUPPLY BOND",
    ),
    "CASUALTY": (
        "BILBOARD", "CASH IN SAFE", "CASUALTY", "CYBER INSURANCE",
        "FIDELITY GUARAN", "HOLE IN ONE", "MONEY INSURANCE", "MOVEABLE PROPER",
    ),
    "CREDIT": ("CREDIT", "EXPORT INS."),
    "LIABILITY": (
        "COMPREHENSIVE L", "DIRECTOR OFF", "EMPLOYERS LIAB",
        "PRODUCT LIAB", "PROF INDEMNITY", "PUBLIC LIAB",
    ),
    "MARINE": ("BUILDER RISK", "MARINE CARGO", "MARINE HULL"),
    "MOTOR": ("CPM/CPE", "ELECTRIC VEHICLE", "HEAVY EQUIPMENT", "MOTOR"),
    "NON MARINE": ("CAR", "CECR", "EAR", "EEI", "FIRE", "IAR", "MB", "ON SHORE", "PAR"),
    "PERSONAL ACCDT": ("PA",),
}

# Referensi hari libur yang ada pada source v3.9. Untuk tahun baru, isi
# config/holidays.csv sesuai kalender operasional RU sebelum memakai KPI final.
SOURCE_HOLIDAYS_2025 = {
    date(2025, 1, 1), date(2025, 1, 29), date(2025, 2, 14),
    date(2025, 3, 29), date(2025, 3, 30), date(2025, 3, 31),
    date(2025, 4, 1), date(2025, 4, 2), date(2025, 4, 3), date(2025, 4, 4),
    date(2025, 4, 18), date(2025, 5, 1), date(2025, 5, 12),
    date(2025, 5, 29), date(2025, 6, 1), date(2025, 6, 7),
    date(2025, 6, 27), date(2025, 8, 17), date(2025, 9, 5),
    date(2025, 12, 25), date(2025, 12, 26),
    date(2026, 1, 1), date(2026, 1, 2),
}
SOURCE_RAMADAN_PERIODS = ((date(2025, 3, 1), date(2025, 3, 30)),
                          (date(2026, 2, 18), date(2026, 3, 19)))

# Tahun 2026 dalam script historis BELUM memiliki kalender libur lengkap.
# Mode sumber nyata tetap dijalankan, tetapi memberi peringatan validasi.
CALENDAR_VERIFIED_YEARS = frozenset({2025})

REQUIRED_SOURCE_COLUMNS = ("DATE EMAIL", "START WF", "COB", "CLASS")
