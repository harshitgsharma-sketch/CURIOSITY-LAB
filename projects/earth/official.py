"""Restless Earth with NASA FIRMS (pre-registered K2): are fires becoming more common in Rajasthan? Runs only with FIRMS_MAP_KEY."""
import numpy as np
import pandas as pd

from shared import official as O
from shared import page as P
from shared import stats as T

RAJASTHAN_BOX = (69.5, 23.0, 78.3, 30.2)


def run():
    claims, panels, notes = [], [], []
    last = pd.Timestamp.utcnow().year - 1
    s = O.firms_daily("rajasthan", RAJASTHAN_BOX, "2012-01-01", f"{last}-12-31")
    if s is not None:
        ann = s.groupby(s.index.year).sum()
        ann = ann[ann.index <= last]
        if len(ann) >= 10:
            r, _, null = T.block_trend(np.log1p(ann.values), block=3, seed=T.seed_for("earth", "fires"), return_null=True)
            p1 = T.emp_p(null, r, "greater")                  # one-sided (rising), as pre-registered
            slope = float(np.polyfit(ann.index.values, np.log1p(ann.values), 1)[0])
            v = P.verdict(p1, p1, np.expm1(slope) >= 0.02) if r > 0 else "not supported"
            claims.append(P.claim("ea-fires", "Fires are becoming more common in Rajasthan",
                                  f"{P.LEAD[v]}: satellite fire detections in and around Rajasthan changed by about {np.expm1(slope):+.0%} a year over "
                                  f"{ann.index.min()}–{ann.index.max()} (rank trend {r:+.2f}).",
                                  f"NASA FIRMS VIIRS detections in the state's bounding box (includes edges of neighbouring states); 3-year blocks shuffled, "
                                  f"one-sided {P.fmt_p(p1)}. Pre-registered (K2).", v, "Fires in Rajasthan", None, {"kind": "p", "value": p1, "adj": p1},
                                  tags=["rajasthan"]))
        panels.append(P.local(P.chart("Fires in Rajasthan",
                                      "Satellite fire detections per year (NASA FIRMS, VIIRS) in Rajasthan's bounding box: crop-residue burning, forest and scrub fires, and some industrial heat sources.",
                                      [P.bars(list(ann.index), P.ys(ann.values, 0), "Detections", "--accent")], {"showlegend": False})))
    note = O.status_note()
    if note:
        notes.append(f"<li>{note}</li>")
    return claims, panels, notes
