# -*- coding: utf-8 -*-
"""Optional Gregorian-to-Jalali (Shamsi) date formatting for Persian Unigram Ultra."""

import datetime
import re


JALALI_MONTHS = (
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
)

_GREGORIAN_MONTHS = {
    # English full & short
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
    # Persian names of Gregorian months used by Telegram / Unigram Persian packs
    "ژانویه": 1, "ژانويه": 1,
    "فوریه": 2, "فوريه": 2,
    "مارس": 3,
    "آوریل": 4, "آوريل": 4, "اپریل": 4, "آپریل": 4,
    "مه": 5, "می": 5, "مى": 5,
    "ژوئن": 6, "جون": 6,
    "ژوئیه": 7, "ژوئيه": 7, "جولای": 7, "ژولای": 7,
    "اوت": 8, "آگوست": 8, "آگست": 8,
    "سپتامبر": 9,
    "اکتبر": 10,
    "نوامبر": 11,
    "دسامبر": 12,
}

_DIGIT_TO_ASCII = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_DIGIT_TO_PERSIAN = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_BIDI_CHARS_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\u200b\xa0]+")

_MONTH_PATTERN = "|".join(sorted((re.escape(k) for k in _GREGORIAN_MONTHS), key=len, reverse=True))
_DAY_MONTH_YEAR_RE = re.compile(
    r"^\s*(\d{1,2})\s+(" + _MONTH_PATTERN + r")(?:\s*,?\s*(\d{4}))?\s*$",
    re.IGNORECASE,
)
_MONTH_DAY_YEAR_RE = re.compile(
    r"^\s*(" + _MONTH_PATTERN + r")\s+(\d{1,2})(?:\s*,?\s*(\d{4}))?\s*$",
    re.IGNORECASE,
)
_ISO_DATE_RE = re.compile(r"^\s*(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\s*$")
_DMY_DATE_RE = re.compile(r"^\s*(\d{1,2})[/.](\d{1,2})[/.](\d{4})\s*$")

PERSIAN_GREGORIAN_MONTH_KEYWORDS = tuple(
    k for k in _GREGORIAN_MONTHS if any("\u0600" <= ch <= "\u06ff" for ch in k)
)


def gregorian_to_jalali(gy, gm, gd):
    """Convert a Gregorian date (year, month, day) to Jalali (jy, jm, jd)."""
    g_d_m = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666
        + (365 * gy)
        + ((gy2 + 3) // 4)
        - ((gy2 + 99) // 100)
        + ((gy2 + 399) // 400)
        + gd
        + g_d_m[gm - 1]
    )
    jy = -1595 + (33 * (days // 12053))
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + (days // 31)
        jd = 1 + (days % 31)
    else:
        jm = 7 + ((days - 186) // 30)
        jd = 1 + ((days - 186) % 30)
    return jy, jm, jd


def format_jalali_date(jy, jm, jd, include_year=True, persian_digits=True):
    month_name = JALALI_MONTHS[jm - 1]
    text = f"{jd} {month_name} {jy}" if include_year else f"{jd} {month_name}"
    return text.translate(_DIGIT_TO_PERSIAN) if persian_digits else text


def convert_date_label_to_jalali(text, default_year=None, persian_digits=True):
    """Convert a Unigram Gregorian date separator label to Persian Jalali.

    Returns the original text unchanged if it is not a recognized Gregorian date
    (e.g. 'Today', 'امروز', 'Monday', or already Jalali).
    """
    if not text:
        return text
    cleaned = _BIDI_CHARS_RE.sub(" ", str(text)).strip().translate(_DIGIT_TO_ASCII)
    if not cleaned or len(cleaned) > 40:
        return text

    year = None
    month = None
    day = None
    has_year = False

    m = _DAY_MONTH_YEAR_RE.match(cleaned)
    if m:
        day = int(m.group(1))
        month = _GREGORIAN_MONTHS.get(m.group(2).lower())
        if m.group(3):
            year = int(m.group(3))
            has_year = True
    else:
        m = _MONTH_DAY_YEAR_RE.match(cleaned)
        if m:
            month = _GREGORIAN_MONTHS.get(m.group(1).lower())
            day = int(m.group(2))
            if m.group(3):
                year = int(m.group(3))
                has_year = True
        else:
            m = _ISO_DATE_RE.match(cleaned)
            if m:
                year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
                has_year = True
            else:
                m = _DMY_DATE_RE.match(cleaned)
                if m:
                    day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    has_year = True

    if month is None or day is None:
        return text

    if year is None:
        year = default_year if default_year is not None else datetime.date.today().year
    # Reject already-Jalali years (e.g. 1405) or invalid calendar dates
    if year < 1900 or year > 2200:
        return text
    try:
        datetime.date(year, month, day)
    except ValueError:
        return text

    jy, jm, jd = gregorian_to_jalali(year, month, day)
    return format_jalali_date(jy, jm, jd, include_year=has_year, persian_digits=persian_digits)
