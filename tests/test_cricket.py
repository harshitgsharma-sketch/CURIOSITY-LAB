"""Key cricket logic on small synthetic inputs (no downloads needed)."""
import numpy as np
import pandas as pd

from projects.cricket import analysis as A
from projects.cricket import geo


def _match(**kw):
    base = {"comp": "ODIs", "year": 2019, "team1": "India", "team2": "Australia", "city": "Mumbai", "venue": "Wankhede Stadium, Mumbai"}
    base.update(kw)
    return base


def test_home_mapping():
    assert geo.home_side(_match()) == "team1"
    assert geo.home_side(_match(city="Sydney", venue="Sydney Cricket Ground")) == "team2"
    assert geo.home_side(_match(city="Dubai", venue="Dubai International Cricket Stadium")) == "neutral"
    assert geo.home_side(_match(city="Hamilton", venue="Bermuda National Stadium, Hamilton")) == "neutral"
    assert geo.home_side(_match(city="Atlantis", venue="Nowhere")) is None
    ipl = _match(comp="IPL", year=2019, team1="Mumbai Indians", team2="Chennai Super Kings")
    assert geo.home_side(ipl) == "team1"
    assert geo.home_side(dict(ipl, year=2020)) == "neutral"  # season played in the UAE
    assert geo.team("Delhi Daredevils") == "Delhi Capitals"


def _league(rng, strength, seasons=12, teams=8):
    rows = []
    for y in range(2000, 2000 + seasons):
        s = rng.normal(0, strength, teams)
        for i in range(teams):
            for j in range(teams):
                if i == j:
                    continue
                p = 1 / (1 + np.exp(-(s[i] - s[j])))
                rows.append({"comp": "IPL", "year": y, "team1": f"T{i}", "team2": f"T{j}", "decided": True, "result": "win",
                             "win_team": f"T{i}" if rng.random() < p else f"T{j}", "full": True})
    return pd.DataFrame(rows)


def test_luck_share_separates_lottery_from_skill():
    rng = np.random.default_rng(5)
    lottery = A.luck(_league(rng, 0.0), "IPL", n_sim=300)
    skill = A.luck(_league(rng, 1.5), "IPL", n_sim=300)
    assert lottery["share"] > 0.75 and lottery["p"] > 0.05
    assert skill["share"] < 0.5 and skill["p"] < 0.01


def test_hot_hand_null_on_random_careers():
    """Batters whose scores are independent draws should show no hot hand."""
    rng = np.random.default_rng(8)
    rows, dates = [], []
    for pl in range(150):
        mu = rng.uniform(15, 45)
        for k in range(40):
            mid = f"m{pl}-{k}"
            rows.append({"mid": mid, "comp": "ODIs", "inn": pl * 100 + k, "pid": f"p{pl}", "runs": int(rng.exponential(mu)), "balls": 30, "out": True})
            dates.append({"mid": mid, "date": pd.Timestamp("2010-01-01") + pd.Timedelta(days=10 * k)})
    res = A.hot_hand(pd.DataFrame(rows), pd.DataFrame(dates), "ODIs", n_perm=300, block="player")
    assert res["p"] > 0.01
    assert abs(res["excess"]) < 3


def test_close_flag():
    M = pd.DataFrame([
        {"comp": "T20Is", "clean_limited": True, "overs_limit": 20, "inn2_balls": 118, "by_runs": np.nan, "by_wickets": 3, "result": "win"},
        {"comp": "T20Is", "clean_limited": True, "overs_limit": 20, "inn2_balls": 100, "by_runs": np.nan, "by_wickets": 3, "result": "win"},
        {"comp": "T20Is", "clean_limited": True, "overs_limit": 20, "inn2_balls": 120, "by_runs": 8, "by_wickets": np.nan, "result": "win"},
        {"comp": "ODIs", "clean_limited": True, "overs_limit": 50, "inn2_balls": 300, "by_runs": 45, "by_wickets": np.nan, "result": "win"},
        {"comp": "IPL", "clean_limited": False, "overs_limit": 20, "inn2_balls": 119, "by_runs": np.nan, "by_wickets": 1, "result": "win"},
    ])
    assert list(A.close_flag(M)) == [True, False, True, False, False]
