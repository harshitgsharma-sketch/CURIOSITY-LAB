"""Findings that changed after the first build's critical review."""

HISTORY = [
    {"date": "2026-11-27", "change": "Rain → food prices: from 9 years to 25", "verdict": "not supported",
     "anchor": "rain-and-food-prices",
     "before": "The staple index needed every one of 12 foods in every year, leaving 9 monsoons (correlation +0.14) and 3 for pulses.",
     "after": "Each year averages the foods with complete data (4+ for staples): 25 monsoons, correlation −0.22 (range −0.54 to +0.12) — uncertain.",
     "why": "Dropping a year whenever one commodity was missing threw away most of the evidence."},
]
