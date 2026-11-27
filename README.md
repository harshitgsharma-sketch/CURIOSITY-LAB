# Curiosity Lab

Evidence-first dashboards on everyday topics. Each one takes popular claims, tests them honestly against chance with free public data, and says in plain language what holds up.

The hub page leads with findings across all dashboards (claims grouped by verdict), followed by a card per dashboard. Every dashboard page follows the same order: verdict → where things stand now → the evidence that settles it → supporting detail → method (collapsed) → sources and data coverage.

## Dashboards

| # | Dashboard | Question | Data | Status |
|---|-----------|----------|------|--------|
| 1 | **Luck or Skill?** | Which popular cricket beliefs survive a fair test against chance? | [Cricsheet](https://cricsheet.org/downloads/) ball-by-ball (Tests, ODIs, T20Is, IPL) | Built |
| 2 | Monsoon to Plate | Does a weak monsoon really push up food prices? | IMD rainfall, mandi prices (data.gov.in) | Planned |
| 3 | Hype Meter | Do attention spikes fade on a predictable curve? | Wikipedia pageviews API | Planned |
| 4 | Word Weather | Which words rise and fall in books? | Google Books Ngram | Planned |
| 5 | Breathe | What drives India's bad-air days? | OpenAQ / CPCB | Planned |
| 6 | The Body's Calendar | Births by day of year, flu seasons | US births (FiveThirtyEight), WHO FluNet | Planned |
| 7 | Restless Earth | Do quakes, fires and disasters cluster beyond chance? | USGS, NASA FIRMS, GDACS | Planned |
| 8 | Orbit Traffic | Launch cadence, crowded orbits, near-Earth asteroids | CelesTrak, Launch Library 2, NASA NeoWs | Planned |
| 9 | Pop Song Evolution | Are hits getting shorter? | Billboard Hot 100 open dataset | Planned |
| 10 | Anti-Incumbency Index | Do Indian voters throw out sitting MLAs? | TCPD Lok Dhaba | Planned |

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python run.py                    # --refresh forces fresh downloads; --only cricket builds one dashboard
python3 -m http.server 8778 --directory site
```

Open http://localhost:8778. Downloads are cached in `data/` (not committed); the cricket build takes about a minute after the first download (~70 MB of zips).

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

- **Cricket:** Cricsheet withholds all matches involving Afghanistan's men's team. No match start times, so dew and day/night effects can't be tested. Women's cricket is a planned extension.
- The statistical cycle tools from Time-Cycles (spectral tests, turning points) were not carried over; `shared/` keeps only general-purpose tests.
