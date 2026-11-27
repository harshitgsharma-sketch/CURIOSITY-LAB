"""Findings that changed after the first build's critical review."""

HISTORY = [
    {"date": "2026-11-27", "change": "'Hits stay on the chart longer': from 'Partly holds' to 'Doesn't hold'", "verdict": "not supported",
     "anchor": "weeks-on-the-chart",
     "before": "Marked 'Partly holds' because the era difference was significant (p < 0.001).",
     "after": "The difference runs the other way: median 5 weeks for 2015+ debuts vs 15 in 2000–14.",
     "why": "A two-sided test only says something changed; a claim holds only if the change goes the claimed way. Every claim now checks direction."},
]
