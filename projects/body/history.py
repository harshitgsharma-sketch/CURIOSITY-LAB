"""Findings that changed after the first build's critical review."""

HISTORY = [
    {"date": "2026-11-27", "change": "Special days: reference days no longer include holidays", "verdict": "supported",
     "anchor": "holidays-and-special-days",
     "before": "Holidays 31% fewer births (lower on 139 of 144 dates), compared with the same weekday 1–2 weeks either side, other holidays included.",
     "after": "Holidays 34% fewer (141 of 144). Friday the 13th (−5.7%), Halloween (−12.3%) and Valentine's (+5.6%) unchanged: their comparison days held no holidays.",
     "why": "A holiday among the comparison days drags the 'usual' level down (or up) and distorts the gap; reference days now skip holidays and other special dates."},
]
