"""Findings that changed after the first build's critical review."""

HISTORY = [
    {"date": "2026-11-27", "change": "Weekend dip: from 'Partly holds' to 'Doesn't hold'", "verdict": "not supported",
     "anchor": "the-weekly-rhythm-of-reading",
     "before": "Two-sided test (p = 0.002) passed as evidence that people read less at weekends.",
     "after": "Weekends actually get about 1% more views; only desktop drops (−19%) while phones rise (+14%). One-sided test for 'less': no.",
     "why": "The first test asked 'is there any difference?', and the difference ran the other way from the claim."},
    {"date": "2026-11-27", "change": "Anniversaries: added a placebo date", "verdict": "supported", "anchor": "anniversaries",
     "before": "Anniversary day vs the weeks around it only.",
     "after": "The same test 100 days later shows no bump, so the anniversary effect isn't an artefact of the method.",
     "why": "A fair null runs the identical procedure on dates where no effect is expected."},
]
