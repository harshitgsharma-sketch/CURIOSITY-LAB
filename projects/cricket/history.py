"""Findings that changed after the first build's critical review (shown on the 'What changed' page)."""

HISTORY = [
    {"date": "2026-11-27", "change": "Hot hand: from 'Partly holds' to 'Doesn't hold'", "verdict": "not supported",
     "anchor": "the-hot-hand--does-a-big-score-predict-the-next-one",
     "before": "Next innings +0.7 runs above shuffled careers after a big score (p < 0.001; passed correction, but too small to count).",
     "after": "Shuffling within each batter's year instead: no excess at all (p = 0.62).",
     "why": "Shuffling a whole career breaks up a batter's rise and decline, so ordinary changes in form looked like streaks. A fair null keeps them."},
    {"date": "2026-11-27", "change": "Nervous nineties: now measured per ball faced", "verdict": "not supported",
     "anchor": "the-nervous-nineties--per-ball-faced",
     "before": "Per run reached, 680 dismissals in the 90s vs 861 expected (0.79×).",
     "after": "Per ball faced, 680 vs 837 expected (0.81×): still fewer dismissals than the curve, ranked 13 of 14 bands.",
     "why": "Batters slow down near 100, which by itself lowers the per-run rate. Per ball is the fair measure of nerves; the verdict stands."},
    {"date": "2026-11-27", "change": "Clutch: added a repeatability test", "verdict": "not supported",
     "anchor": "is--clutch--a-repeatable-team-skill",
     "before": "Only 'favourites win close finishes less than ratings predict', which is partly built in by picking close games.",
     "after": "Also: an IPL team's close-finish record doesn't carry to the next season (correlation +0.06, range −0.14 to +0.24).",
     "why": "Choosing games by a close margin pulls results towards 50/50 even without choking; a skill would repeat, and it doesn't."},
    {"date": "2026-11-27", "change": "Latest IPL season's luck share: no false precision", "verdict": "supported",
     "anchor": "latest-readings",
     "before": "'IPL 2026: 100% luck share' shown as a single number.",
     "after": "'≈ all luck': the 2026 table is indistinguishable from coin flips (p = 0.53).",
     "why": "One 10-team season can't pin a share down; saying how it compares with pure chance is honest, a bare percentage isn't."},
]
