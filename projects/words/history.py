"""Findings that changed after the first build's critical review."""

HISTORY = [
    {"date": "2026-11-27", "change": "'OK overtook all right': crossover moved from 1969 to 1996", "verdict": "supported",
     "anchor": "ok-versus-all-right",
     "before": "'okay' + 'OK' counted together: crossover in 1969.",
     "after": "'okay' alone: crossover in 1996. 'OK' is mostly abbreviations (Oklahoma, table entries), which inflated the early count.",
     "why": "A word count must measure the word; abbreviations that share its spelling don't."},
    {"date": "2026-11-27", "change": "Emotion words: reported as the reverse of the claim", "verdict": "not supported",
     "anchor": "emotion-in-books",
     "before": "Wording read 'No: … changed +177%', which hid the direction.",
     "after": "'No — the reverse': relative to everyday nouns, emotion words rose 177% from the 1900s to the 2010s.",
     "why": "When the data run against a claim, the page should say so plainly."},
]
