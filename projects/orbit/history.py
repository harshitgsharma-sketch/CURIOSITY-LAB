"""Findings that changed after the first build's critical review."""

HISTORY = [
    {"date": "2026-11-27", "change": "'Most of orbit is junk': dead satellites now count as junk", "verdict": "mixed",
     "anchor": "what-s-up-there-now",
     "before": "Junk = debris, rocket bodies and unknowns only: 42% of tracked objects, so 'Doesn't hold'.",
     "after": "Junk = anything not working, including ~3,000 dead satellites: about 50%, a coin-flip split rather than a clear majority.",
     "why": "A dead satellite is space junk in every sense that matters; leaving it out understated the claim."},
    {"date": "2026-11-27", "change": "Asteroid near-misses: tested only on asteroids surveys can fully see", "verdict": "not supported",
     "anchor": "asteroid-close-approaches",
     "before": "All recorded close passes: up from ~200 to ~1,700 a year — a dramatic 'rise'.",
     "after": "Big (~1 km+) asteroids only, found almost completely by 2000: about one pass a year, no rise.",
     "why": "New sky surveys find far more small asteroids; counting them all measures our telescopes, not the asteroids."},
]
