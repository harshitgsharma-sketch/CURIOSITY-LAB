# Curiosity Lab

Evidence-first dashboards on everyday topics. Each one takes popular claims, tests them honestly against chance with free public data, and says in plain language what holds up.

Written for a reader in **Udaipur, Rajasthan**. The hub opens with *Udaipur & Rajasthan today* (live local readings) and the claims tested on local data, then every claim by verdict and the ten dashboards. Each dashboard tells its story in the same order: the question people ask → what we found → what it means if you live in Udaipur → local panels → the evidence → method → sources. See [DESIGN.md](DESIGN.md) for the visual rules.

## Dashboards

| # | Dashboard | Question | Data |
|---|-----------|----------|------|
| 1 | **Luck or Skill?** | Which popular cricket beliefs survive a fair test against chance? | [Cricsheet](https://cricsheet.org/downloads/) ball-by-ball (Tests, ODIs, T20Is, IPL) |
| 2 | **Hype Meter** | Does attention rise and fade in predictable ways? | Wikimedia pageviews API |
| 3 | **The Body's Calendar** | Which rhythms in births and flu are real? | US births by day (FiveThirtyEight), WHO FluNet |
| 4 | **Restless Earth** | Do earthquakes follow the Moon, the clock or the calendar? | USGS ComCat, GDACS |
| 5 | **Orbit Traffic** | How crowded is space getting? | CelesTrak SATCAT, JPL close approaches, SILSO sunspots |
| 6 | **Pop Song Evolution** | Are hits getting shorter, sadder and louder? | Billboard Hot 100 (UT Data mirror), Spotify features (TidyTuesday) |
| 7 | **Word Weather** | What do two centuries of books say about us? | Google Books Ngram |
| 8 | **Breathe** | What drives Delhi's bad-air days? | OpenAQ archive (US Embassy New Delhi PM2.5) |
| 9 | **Monsoon to Plate** | Do weak monsoons push up food prices? | ERA5 rain (Open-Meteo), WFP prices (HDX), NOAA ONI |
| 10 | **Anti-Incumbency Index** | Do Indian voters throw out sitting MPs? | TCPD Lok Dhaba (Lok Sabha 1962–2019) |

## The Udaipur layer

| Dashboard | Local view |
|---|---|
| Luck or Skill? | Rajasthan Royals' home edge (Jaipur/Guwahati), chasing at Sawai Mansingh, RR season by season, India at home |
| Hype Meter | Wikipedia interest in Udaipur, Pichola, City Palace, Mewar, Maharana Pratap; the tourist-season test; Battle of Haldighati anniversary |
| The Body's Calendar | India's flu calendar vs the US (no single winter season) |
| Restless Earth | Map and list of M5+ quakes within 1,000 km of Udaipur since 1975 |
| Orbit Traffic | ISRO launches from Sriharikota, Indian satellites, NavIC |
| Pop Song Evolution | Story only: Indian charts aren't in open data |
| Word Weather | 'Rajasthan' vs 'Rajputana', Udaipur and Mewar in English books |
| Breathe | Udaipur vs Delhi air (CAMS model, checked against Delhi's real monitor), Udaipur's month profile, 4-day Udaipur forecast |
| Monsoon to Plate | Udaipur's June–September rain since 1950, El Niño and Udaipur, Rajasthan rain vs Rajasthan market prices, latest Rajasthan prices |
| Anti-Incumbency Index | Rajasthan vs the rest of India, Rajasthan election by election, Udaipur's seat since 1962 |

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python run.py                    # --refresh forces fresh downloads; --only cricket builds one dashboard
python3 -m http.server 8778 --directory site
```

Open http://localhost:8778. Downloads are cached in `data/` (not committed). A full build takes about 1½ minutes once data is cached; the first run downloads everything (~150 MB, about 15 minutes — the Delhi air archive is ~3,500 small files).

```bash
.venv/bin/python -m pytest -q tests
```

## Layout

```
shared/     sources.py (cached downloads, freshness log), stats.py (tests vs chance), page.py (panels, claims, verdicts, writers)
projects/   one package per dashboard; build() returns its page spec; history.py records findings that changed
site/       static site: index (findings hub), dashboard.html?id=…, claims, now, glossary, changes; assets/; data/*.js from run.py
tests/      unit tests for shared stats and key project logic
```

To add a dashboard: create `projects/<id>/__init__.py` with `build()`, add the id to `BUILT` in `projects/__init__.py`, and add glossary terms to `site/assets/glossary.js`.

## Standards every dashboard follows

- Every hit rate sits next to a base rate; effect sizes and p-values are reported together.
- No look-ahead; no overlapping samples in tests (or block methods); Holm correction for the tests on a page.
- Nulls must be fair: if a method imposes structure by itself, the null gets the same method.
- Bootstrap intervals; "uncertain" when they include zero. Too few cases → "Can't be tested".
- Headlines are generated from the numbers. Verdicts: Holds up / Partly holds / Doesn't hold / Can't be tested; green, amber and red mean verdicts only.
- Seeded randomness (`hashlib`, never `hash()`).

See [IMPROVEMENTS.md](IMPROVEMENTS.md) for each dashboard's critical review and what changed.

## Known gaps

- **Cricket:** Cricsheet withholds all matches involving Afghanistan's men's team; no start times, so dew/day-night can't be tested; women's cricket planned.
- **Hype Meter:** pageviews start July 2015; article lists are hand-picked examples.
- **Body's Calendar:** daily US births end in 2014 (newer data sit behind CDC WONDER's form); FluNet coverage varies by country.
- **Restless Earth:** NASA FIRMS (wildfires) needs a personal API key; GDACS alerts shown but not tested.
- **Orbit Traffic:** Launch Library 2 rate-limits scripts and NASA NeoWs needs a key, so launches come from SATCAT and asteroids from JPL's API.
- **Pop Song Evolution:** Spotify's audio-features API is closed to new apps; features stop in 2021.
- **Word Weather:** the Ngram corpus ends in 2022.
- **Breathe:** OpenAQ's API needs a key and CPCB's portal blocks scripts, so Delhi uses the US Embassy monitor (public archive) and Udaipur uses the CAMS air-quality model, which can't see fireworks.
- **Monsoon to Plate:** IMD rainfall and Agmarknet prices need a data.gov.in key; ERA5 reanalysis and WFP prices stand in. WFP's Udaipur market series stops in July 2023, so current local prices come from other Rajasthan markets.
- **Anti-Incumbency:** Lok Dhaba's download service didn't answer scripts; TCPD's GitHub has Lok Sabha only, to 2019 (no MLAs, no 2024).
- The cycle tools from Time-Cycles (spectral tests, turning points) weren't carried over; `shared/` keeps general-purpose tests.
