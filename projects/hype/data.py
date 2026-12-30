"""Wikipedia pageviews (Wikimedia REST API, no key). Daily human ('user' agent) views since July 2015."""
import json
import urllib.parse

import pandas as pd

from shared import sources as S

API = "https://wikimedia.org/api/rest_v1/metrics/pageviews"
START, END = "20150701", None

RESOLUTIONS = ["Dieting", "Weight_loss", "Physical_fitness", "Smoking_cessation", "Veganism", "Meditation",
               "Running", "Gym", "Intermittent_fasting", "Dry_January", "Mindfulness", "Yoga"]
DEATHS = ["Prince_(musician)", "David_Bowie", "Stephen_Hawking", "Kobe_Bryant", "Elizabeth_II", "Matthew_Perry",
          "Shane_Warne", "Lata_Mangeshkar", "Diego_Maradona", "Avicii", "Anthony_Bourdain", "Chadwick_Boseman",
          "Sushant_Singh_Rajput", "Irrfan_Khan", "Aretha_Franklin", "Stan_Lee", "Karl_Lagerfeld", "Ruth_Bader_Ginsburg",
          "Sean_Connery", "Tina_Turner", "Henry_Kissinger", "Pelé", "Mikhail_Gorbachev", "Olivia_Newton-John",
          "Ratan_Tata", "Zakir_Hussain", "Manmohan_Singh", "Liam_Payne", "Pope_Francis", "Ozzy_Osbourne",
          "Toni_Morrison", "Chester_Bennington", "Kirk_Douglas", "Sridevi", "Rishi_Kapoor"]
ANNIVERSARIES = {"Titanic": (4, 15), "Attack_on_Pearl_Harbor": (12, 7), "Normandy_landings": (6, 6), "September_11_attacks": (9, 11),
                 "Atomic_bombings_of_Hiroshima_and_Nagasaki": (8, 6), "Apollo_11": (7, 20), "Assassination_of_John_F._Kennedy": (11, 22),
                 "Chernobyl_disaster": (4, 26), "Jallianwala_Bagh_massacre": (4, 13), "Assassination_of_Mahatma_Gandhi": (1, 30),
                 "Fall_of_the_Berlin_Wall": (11, 9), "Partition_of_India": (8, 15), "Battle_of_Hastings": (10, 14),
                 "Guy_Fawkes_Night": (11, 5), "Bastille_Day": (7, 14),
                 "Battle_of_Haldighati": (6, 18)}
UDAIPUR = ["Udaipur", "Lake_Pichola", "City_Palace,_Udaipur", "Fateh_Sagar_Lake", "Mewar", "Maharana_Pratap", "Rajasthan", "Kumbhalgarh"]
BUZZ = ["ChatGPT", "Non-fungible_token", "Metaverse", "Clubhouse_(app)", "Fidget_spinner", "Pokémon_Go", "Wordle",
        "Squid_Game", "Bitcoin", "Blockchain", "Dogecoin", "Ice_Bucket_Challenge", "Harlem_Shake_(meme)", "Tiger_King_(TV_series)",
        "Among_Us", "Threads_(social_network)", "Vine_(service)", "Google_Glass"]


def _end():
    return (pd.Timestamp.utcnow().normalize() - pd.Timedelta(days=1)).strftime("%Y%m%d")


def article(title, access="all-access"):
    t = urllib.parse.quote(title, safe="")
    url = f"{API}/per-article/en.wikipedia/{access}/user/{t}/daily/{START}00/{_end()}00"
    raw = S.get(url, f"wiki_{access}_{title.replace('/', '_')}.json", max_age=7 * S.DAY, pause=0.2)
    items = json.loads(raw).get("items", [])
    s = pd.Series({pd.Timestamp(i["timestamp"][:8]): i["views"] for i in items}, dtype=float).sort_index()
    return s.asfreq("D")


def aggregate(access="all-access"):
    url = f"{API}/aggregate/en.wikipedia/{access}/user/daily/{START}00/{_end()}00"
    items = json.loads(S.get(url, f"wiki_aggregate_{access}.json", max_age=7 * S.DAY))["items"]
    s = pd.Series({pd.Timestamp(i["timestamp"][:8]): i["views"] for i in items}, dtype=float).sort_index()
    S.log("Wikipedia pageviews (English)", s.index[-1])
    return s


MISSING = []


def load_group(titles):
    out = {}
    for t in titles:
        try:
            s = article(t)
            if s.notna().sum() > 365:
                out[t] = s
        except Exception as e:
            MISSING.append(f"{t} ({type(e).__name__})")  # reported on the page
    return out


# ------------------------------------------------------------------ random notable deaths (pre-registered R4)

WIKIDATA = "https://query.wikidata.org/sparql"
DEATH_QUERY = """SELECT ?p ?d ?n ?a WHERE {{ ?p wdt:P570 ?d .
FILTER(?d >= "{a}T00:00:00Z"^^xsd:dateTime && ?d < "{b}T00:00:00Z"^^xsd:dateTime)
?p wdt:P31 wd:Q5 ; wikibase:sitelinks ?n . FILTER(?n >= 40)
?a schema:about ?p ; schema:isPartOf <https://en.wikipedia.org/> . }}"""


def notable_deaths(first="2016-08-01", last="2025-12-01"):
    """Wikidata humans with a recorded date of death in [first, last), an English Wikipedia article and >= 40 sitelinks.
    Queried half-year by half-year (one big query times out). Returns DataFrame qid, title, died."""
    import hashlib  # noqa: F401  (seeding lives in the caller)
    edges = list(pd.date_range(first, last, freq="6MS")) + [pd.Timestamp(last)]
    rows = []
    for a, b in zip(edges[:-1], edges[1:]):
        q = DEATH_QUERY.format(a=f"{a:%Y-%m-%d}", b=f"{b:%Y-%m-%d}")
        url = f"{WIKIDATA}?{urllib.parse.urlencode({'query': q, 'format': 'json'})}"
        raw = S.get(url, f"wikidata_deaths_{a:%Y%m}.json", max_age=365 * S.DAY, timeout=120, pause=2.0)
        for r in json.loads(raw)["results"]["bindings"]:
            rows.append({"qid": r["p"]["value"].rsplit("/", 1)[-1], "died": pd.Timestamp(r["d"]["value"][:10]),
                         "title": urllib.parse.unquote(r["a"]["value"].rsplit("/wiki/", 1)[-1])})
    df = pd.DataFrame(rows).drop_duplicates("qid")
    df["qnum"] = df["qid"].str[1:].astype(int)
    S.log("Wikidata: notable deaths (sample frame)", df["died"].max())
    return df.sort_values("qnum").reset_index(drop=True)
