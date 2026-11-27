"""Lok Sabha candidate histories from TCPD's Lok Dhaba (Trivedi Centre for Political Data, Ashoka University),
as published in TCPD's own GitHub repository (the Lok Dhaba site itself was unreachable for scripts)."""
import io

import pandas as pd

from shared import sources as S

BASE = "https://raw.githubusercontent.com/tcpd/lokdhaba/HEAD/www/incumbency/assets"


def load():
    parts = []
    for n in range(3, 18):
        raw = S.get(f"{BASE}/ge-incumbency-{n}.csv", f"tcpd_ge_incumbency_{n}.csv", max_age=180 * S.DAY)
        parts.append(pd.read_csv(io.BytesIO(raw), low_memory=False))
    df = pd.concat(parts, ignore_index=True)
    df = df.drop_duplicates(["pid", "Assembly_No", "Poll_No", "Constituency_Name"])
    df = df[df["Poll_No"] == 0]                                   # general elections only (no by-polls)
    for c in ("Incumbent", "Turncoat"):
        df[c] = df[c].astype(str).str.upper().eq("TRUE")
    df["won"] = df["Position"] == 1
    S.log("TCPD Lok Dhaba: Lok Sabha candidates", int(df["Year"].max()))
    return df
