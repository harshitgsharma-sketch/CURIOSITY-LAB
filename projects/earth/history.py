"""Findings that changed after the first build's critical review."""

HISTORY = [
    {"date": "2026-11-27", "change": "Earthquake trend: robustness check and no untested explanations", "verdict": "mixed",
     "anchor": "big-earthquakes-per-year",
     "before": "'A rising trend' in M6+ quakes (r = +0.28, p = 0.04), and the M5 rise explained as 'more seismometers' without a test.",
     "after": "Described as a slight drift that fails correction; at M6.5+ it shrinks to +0.23 (p = 0.11). Detection is named as a possibility, not a finding.",
     "why": "Changes in magnitude scales can shift counts near a cut-off, so a trend must survive a higher cut-off; explanations must be tested or labelled as guesses."},
    {"date": "2026-11-27", "change": "Timing tests use independent quakes only", "verdict": "not supported", "anchor": "effect-of-removing-aftershocks",
     "before": "Aftershock sequences counted as separate events (they bunch in time and could fake Moon or clustering effects).",
     "after": "Aftershocks removed with Gardner–Knopoff windows; Moon, clock, calendar and clustering tests all run on independent M6+ quakes.",
     "why": "One big quake brings dozens of others within days; counting them all would make chance timing look meaningful."},
]
