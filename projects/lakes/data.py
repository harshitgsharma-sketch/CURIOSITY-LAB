"""Monthly water area of Udaipur's lakes from the JRC Global Surface Water reservoir extents (Landsat, 1984–2021).

Each reservoir file holds the month's mapped water, the area the satellite couldn't see (cloud, gaps) and JRC's
gap-filled estimate (`waterArea`), plus the lake's largest mapped extent (`mweArea`). Lakes are keyed by their
Global Dam Watch id; each id was matched to its lake from the mask's coordinates (JRC `Reservoirs/RMWE/<id>.tif`):
9561 spans 73.658–73.686 E, 24.588–24.615 N (Fateh Sagar); 19284 spans 73.790–73.830 E, 24.548–24.591 N (Udai Sagar).
Pichola is not in Global Dam Watch, so JRC publishes no series for it."""
import io

import pandas as pd

from shared import sources as S

LAKES = {9561: "Fateh Sagar", 19284: "Udai Sagar", 1789: "Jaisamand", 1772: "Rajsamand"}
CITY = (9561, 19284)                      # inside Udaipur; the other two are the district's big reservoirs
URL = "https://storage.googleapis.com/global-surface-water/Reservoirs/Extents2/{}.csv"
MAX_GAP = 0.05                            # drop months with more than 5% of the lake unobserved (pre-registered)


def parse(raw: bytes) -> pd.DataFrame:
    """JRC extents CSV -> monthly frame indexed by month start: water (km²), full (km²), fill (0–1), gap (share unseen)."""
    df = pd.read_csv(io.BytesIO(raw))
    out = pd.DataFrame({
        "water": df["waterArea"].astype(float).values,
        "full": df["mweArea"].astype(float).values,
        "gap": df["ratioNoDataMwe"].astype(float).values,
    }, index=pd.to_datetime(df["date"].str.replace("_", "-") + "-01"))
    out = out.sort_index()
    out = out[~out.index.duplicated()]
    out["fill"] = (out["water"] / out["full"]).clip(0, 1)
    return out


def lake(gdw: int) -> pd.DataFrame:
    df = parse(S.get(URL.format(gdw), f"jrc_reservoir_{gdw}.csv", max_age=90 * S.DAY))
    if len(df):
        S.log(f"JRC Global Surface Water reservoirs ({LAKES[gdw]})", df.index.max() + pd.offsets.MonthEnd(0))
    return df


def lakes() -> dict:
    """{name: monthly frame} with cloudy months removed."""
    return {name: (d := lake(g))[d["gap"] <= MAX_GAP] for g, name in LAKES.items()}
