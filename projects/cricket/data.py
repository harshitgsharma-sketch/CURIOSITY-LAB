"""Cricsheet ball-by-ball data → tidy tables.

Downloads (cached in data/, refreshed weekly): https://cricsheet.org/downloads/
  tests_json.zip, odis_json.zip, t20s_json.zip (internationals, men's and women's), ipl_json.zip

load() returns a dict of DataFrames (men's matches only for now; women's is a planned extension):
  matches  one row per match: competition, date, teams, toss, result, venue/city, chase details
  bat      one row per batter innings: player id, runs, balls, out
  balls    one row per legal delivery (compact ints): innings key, over, wickets down, balls since
           last wicket, wicket on this ball — for the wicket-clustering test
"""
import io
import json
import zipfile

import numpy as np
import pandas as pd

from shared import sources as S

ZIPS = {"Tests": "tests_json.zip", "ODIs": "odis_json.zip", "T20Is": "t20s_json.zip", "IPL": "ipl_json.zip"}
NOT_DISMISSED = {"retired hurt", "retired not out"}
VERSION = 4
BANDS = 21  # balls faced per 10-run score band (0-9 ... 200+), for per-ball dismissal rates


def _download():
    for name in ZIPS.values():
        S.get(f"https://cricsheet.org/downloads/{name}", name, max_age=7 * S.DAY, timeout=300)
    return [S.path(n) for n in ZIPS.values()]


def _parse_match(doc, comp, mid, inn_counter, bat_rows, ball_cols, band_rows):
    info = doc["info"]
    if info.get("gender") != "male":
        return None
    teams = info.get("teams", [])
    if len(teams) != 2:
        return None
    out = info.get("outcome", {})
    toss = info.get("toss", {})
    dates = info.get("dates") or [None]
    winner = out.get("winner")
    result = "win" if winner else (out.get("result") or "unknown")
    by = out.get("by", {})
    overs_limit = info.get("overs")
    rec = {
        "mid": mid, "comp": comp, "date": pd.Timestamp(dates[0]), "season_raw": str(info.get("season", "")),
        "team1": teams[0], "team2": teams[1], "toss_winner": toss.get("winner"), "toss_decision": toss.get("decision"),
        "winner": winner, "result": result, "method": out.get("method"), "eliminator": out.get("eliminator"),
        "by_runs": by.get("runs"), "by_wickets": by.get("wickets"), "by_innings": by.get("innings"),
        "venue": info.get("venue"), "city": info.get("city"), "overs_limit": overs_limit,
        "event": (info.get("event") or {}).get("name"),
    }
    innings = [i for i in doc.get("innings", []) if not i.get("super_over")]
    rec["n_innings"] = len(innings)
    rec["bat_first"] = innings[0]["team"] if innings else None
    tot_runs, legal_used, wk_lost = [], [], []
    for k, inn in enumerate(innings):
        inn_counter[0] += 1
        ikey = inn_counter[0]
        runs = 0
        legal = 0
        wk = 0
        since = 0
        bat = {}  # player -> [runs, balls, out, order]
        reg = info.get("registry", {}).get("people", {})
        for ov in inn.get("overs", []):
            o = ov["over"]
            for d in ov["deliveries"]:
                ex = d.get("extras", {})
                is_legal = "wides" not in ex and "noballs" not in ex
                b = d["batter"]
                if b not in bat:
                    bat[b] = [0, 0, False, len(bat), np.zeros(BANDS, np.int16)]
                if "wides" not in ex:
                    bat[b][1] += 1
                    bat[b][4][min(bat[b][0] // 10, BANDS - 1)] += 1
                bat[b][0] += d["runs"]["batter"]
                runs += d["runs"]["total"]
                n_wk = 0
                for w in d.get("wickets", []):
                    if w.get("kind") in NOT_DISMISSED:
                        continue
                    n_wk += 1
                    po = w["player_out"]
                    if po not in bat:
                        bat[po] = [0, 0, False, len(bat), np.zeros(BANDS, np.int16)]
                    bat[po][2] = True
                if is_legal:
                    ball_cols["inn"].append(ikey)
                    ball_cols["over"].append(o)
                    ball_cols["wk_before"].append(wk)
                    ball_cols["since"].append(min(since, 255))
                    ball_cols["wicket"].append(1 if n_wk else 0)
                    legal += 1
                    since = 0 if n_wk else since + 1
                elif n_wk:
                    since = 0
                wk += n_wk
        for p, (r, bl, outd, order, bands) in bat.items():
            bat_rows.append((mid, comp, ikey, k + 1, inn["team"], reg.get(p, p), p, r, bl, outd, order + 1))
            band_rows.append(bands)
        tot_runs.append(runs)
        legal_used.append(legal)
        wk_lost.append(wk)
    for k in range(2):
        rec[f"inn{k + 1}_runs"] = tot_runs[k] if len(tot_runs) > k else np.nan
        rec[f"inn{k + 1}_balls"] = legal_used[k] if len(legal_used) > k else np.nan
        rec[f"inn{k + 1}_wkts"] = wk_lost[k] if len(wk_lost) > k else np.nan
    return rec


def _parse_all():
    paths = _download()
    matches, bat_rows, band_rows = [], [], []
    ball_cols = {k: [] for k in ("inn", "over", "wk_before", "since", "wicket")}
    inn_counter = [0]
    for (comp, name), path in zip(ZIPS.items(), paths):
        with zipfile.ZipFile(path) as z:
            for fn in sorted(z.namelist()):
                if not fn.endswith(".json"):
                    continue
                doc = json.load(io.TextIOWrapper(z.open(fn), encoding="utf-8"))
                m = _parse_match(doc, comp, f"{comp}-{fn[:-5]}", inn_counter, bat_rows, ball_cols, band_rows)
                if m:
                    matches.append(m)
    M = pd.DataFrame(matches).sort_values(["date", "mid"]).reset_index(drop=True)
    B = pd.DataFrame(bat_rows, columns=["mid", "comp", "inn", "inn_no", "team", "pid", "name", "runs", "balls", "out", "pos"])
    balls = pd.DataFrame({k: np.asarray(v, dtype=np.int32 if k == "inn" else np.int16) for k, v in ball_cols.items()})
    return {"matches": M, "bat": B, "balls": balls, "bands": np.vstack(band_rows)}


def load():
    paths = _download()
    d = S.cached("cricket_parsed", paths, _parse_all, version=VERSION)
    M = d["matches"].copy()
    M["year"] = M["date"].dt.year
    M["season"] = M["year"]  # IPL seasons sit inside one calendar year; internationals use calendar years
    for comp in ZIPS:
        sub = M[M["comp"] == comp]
        if len(sub):
            S.log(f"Cricsheet {comp} (men's)", sub["date"].max())
    return {"matches": M, "bat": d["bat"], "balls": d["balls"], "bands": d["bands"]}
