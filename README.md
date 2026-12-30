# Curiosity Lab

Evidence-first dashboards on everyday topics. Each one takes popular claims, tests them honestly against chance with free public data, and says in plain language what holds up.

Written for a reader in **Udaipur, Rajasthan**. The hub opens with *Udaipur & Rajasthan today* (live local readings) and the claims tested on local data, then every claim by verdict, the twelve dashboards, and five pages that check the site's own work. Each dashboard tells its story in the same order: the question people ask → what we found → what it means if you live in Udaipur → local panels → the evidence → method → sources. See [DESIGN.md](DESIGN.md) for the visual rules.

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
| 11 | **Is Udaipur Getting Hotter?** | Which local climate claims survive a fair test? | ERA5 (Open-Meteo), checked against NOAA GHCN Udaipur stations |
| 12 | **Udaipur's Lakes** | Do weak monsoons leave the lakes low, and how long do they take to recover? | JRC Global Surface Water reservoir extents (Landsat, 1984–2021), ERA5 rain |

## Across dashboards

Five pages test the site itself. Each was pre-registered in [research/PREREGISTRATION.md](research/PREREGISTRATION.md) before its data
were analysed; results and failures are summarised in [research/RESULTS.md](research/RESULTS.md).

| Page | What it asks |
|---|---|
| **Connections** | Tests that join two datasets: monsoon × elections, stubble-season wind × Delhi smog, IPL results × fans' Wikipedia reading, earthquakes × how fast attention fades; the monsoon chain (rain → food → rural demand → markets → votes), with plug-in points for Automobiles and Asset-Classes data |
| **The Hot Hand Atlas** | The same streak test and luck share in cricket, music charts, the monsoon and earthquakes, with negative and positive controls (round 2 adds a coin-toss negative control) |
| **Robustness & Time Machine** | Each verdict re-run hundreds of reasonable ways (specification curves), plus "when did it become true?" timelines |
| **Forecast Ledger** | Predictions written down before the data exist (`forecasts/ledger.json`, append-only), backtested and scored automatically |
| **Myth Matrix** | Do the beliefs people talk about most hold up more often? |

Reader features: every claim has its own page (`claim.html?id=…`) with a "shuffle the universe" replay of the test against chance where
the test supports one, its robustness and timeline, and a 1080×1080 share card in English or Hindi. `quiz.html` asks readers to guess
before they see the verdict and scores them with the Brier score (stored only in their browser).

## The Udaipur layer

| Dashboard | Local view |
|---|---|
| Luck or Skill? | Rajasthan Royals' home edge (Jaipur/Guwahati), chasing at Sawai Mansingh, RR season by season, India at home |
| Hype Meter | Wikipedia interest in Udaipur, Pichola, City Palace, Mewar, Maharana Pratap; the tourist-season test; Battle of Haldighati anniversary |
| The Body's Calendar | India's flu calendar vs the US (no single winter season); India has no yearly flu cycle that beats red noise |
| Restless Earth | Map and list of M5+ quakes within 1,000 km of Udaipur since 1975 |
| Orbit Traffic | ISRO launches from Sriharikota, Indian satellites, NavIC |
| Pop Song Evolution | Story only: Indian charts aren't in open data |
| Word Weather | 'Rajasthan' vs 'Rajputana', Udaipur and Mewar in English books |
| Breathe | Udaipur vs Delhi air (CAMS model, checked against Delhi's real monitor), Udaipur's month profile, 4-day Udaipur forecast |
| Monsoon to Plate | Udaipur's June–September rain since 1950, El Niño and Udaipur, Rajasthan rain vs Rajasthan market prices, latest Rajasthan prices |
| Anti-Incumbency Index | Rajasthan vs the rest of India, Rajasthan election by election, Udaipur's seat since 1962 |
| Is Udaipur Getting Hotter? | The whole page is local: summers, nights, winters, the first 40 °C day, monsoon spread, downpours, humid heat |
| Udaipur's Lakes | The whole page is local: Fateh Sagar and Udai Sagar month by month, Jaisamand and Rajsamand, after dry monsoons, the summer drawdown |
| Forecast Ledger | Udaipur's 2027 monsoon (two methods), first 40 °C day, monsoon onset, tourist season and post-monsoon lake fill, on the record |

## For readers: Hindi, your questions, workshops, press

- **हिंदी:** `site/hi.html` lists every claim in Hindi (Udaipur and Rajasthan first); any claim page takes `&lang=hi`. Share cards come in
  Hindi or English, square (chats) or tall (WhatsApp status).
- **You asked, we tested:** readers send claims with the GitHub issue form (`.github/ISSUE_TEMPLATE/claim.yml`) or an optional form you
  set in `site/assets/submit.js`. Triage and the monthly routine: [reader/README.md](reader/README.md).
- **Workshop "Can you beat chance?"** (90 minutes, school or college): [workshop/README.md](workshop/README.md), with printable cards
  (`site/workshop/cards.html`) and slides (`site/workshop/slides.html`).
- **Press pack:** five Udaipur findings drafted for local papers, in Hindi and English: [press/README.md](press/README.md). Drafts only.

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

`.github/workflows/refresh.yml` re-runs everything every Monday (08:00 in Udaipur): it downloads what is out of date, runs the tests,
scores forecasts whose outcome has arrived, logs any verdict that changed to `history/auto_changes.json` (shown on *What changed*), runs
the tests again on the rebuilt site, commits the new numbers and publishes. If a scheduled run fails it opens an issue titled
"Weekly refresh failed" (or comments on the open one). The runner image is pinned (`ubuntu-24.04`, Python 3.12) so a GitHub image change
can't silently freeze the site again. `tests.yml` runs the tests on every pull request, and `pages.yml` publishes only after they pass.
Scheduled workflows run only on the repository's default branch.

## Free keys (optional)

Three official feeds need a free personal key. Without one, the build skips that feed and keeps today's stand-in; nothing breaks. With one,
the pre-registered tests K1–K4 (research/PREREGISTRATION.md) switch on. Add each key as a repository secret (Settings → Secrets and variables →
Actions → New repository secret) with exactly this name; for a local build, export the same name as an environment variable.

| Secret | Unlocks | Sign up |
|---|---|---|
| `DATA_GOV_IN_KEY` | IMD sub-division rainfall (checks the ERA5 stand-in, K4) and Agmarknet mandi prices for Udaipur and Rajasthan | data.gov.in → Sign up (email + mobile OTP) → My Account → *Generate API key* |
| `FIRMS_MAP_KEY` | NASA FIRMS fire counts: stubble fires vs Delhi smog (Breathe, K1); fires in Rajasthan (Restless Earth, K2) | firms.modaps.eosdis.nasa.gov/api/map_key → enter an email → the MAP_KEY arrives by email |
| `OPENAQ_API_KEY` | OpenAQ v3: CPCB monitors near Delhi's US Embassy and in Udaipur, used to check the air stand-ins (K3) | explore.openaq.org → Sign up → verify email → account settings → *API key* |

Keys never appear in file names, logs or the site. If data.gov.in re-issues a resource id, set `AGMARKNET_RESOURCE` or `IMD_SUBDIV_RESOURCE`
(the id shown on the resource's page under *API*). The first keyed FIRMS build makes about 1,200 small requests (cached for good afterwards).

## Renaming the default branch to `main` (steps for the owner; not done)

The default branch is `feat/shared-toolkit-cricket`. To rename it:

1. **Settings → Branches → Default branch → rename** (pencil icon) to `main`. GitHub moves open pull requests, branch protection and
   redirects old links; scheduled workflows (the weekly refresh) follow the default branch automatically.
2. **Settings → Environments → github-pages → Deployment branches and tags:** if it lists `feat/shared-toolkit-cricket`, add `main`
   (otherwise publishing fails with "Branch is not allowed to deploy").
3. In `.github/workflows/pages.yml`, `on.push.branches` already includes `main`; after the rename, delete `feat/shared-toolkit-cricket` from
   that list in a small PR.
4. Each local clone: `git branch -m feat/shared-toolkit-cricket main && git fetch origin && git branch -u origin/main main && git remote set-head origin -a`.
5. Run *Weekly refresh* once by hand (Actions → Weekly refresh → Run workflow) and check the site updates.

## Layout

```
shared/     sources.py (cached downloads), official.py (keyed official feeds), cycles.py (red-noise spectral test, vendored from Time-Cycles), stats.py (tests vs chance), page.py (panels, claims, writers), multiverse.py, forecast.py
projects/   one package per page; build() returns its page spec (cross pages take build(ctx) with every claim); history.py records findings that changed
reader/     triage.json (reader-submitted claims) and the monthly routine; shared/asked.py builds site/data/asked.js from it
workshop/   facilitator notes for the "Can you beat chance?" workshop (cards and slides are in site/workshop/)
press/      press-release drafts (not sent)
research/   PREREGISTRATION.md (hypotheses written before the analysis, plus deviations) and RESULTS.md
forecasts/  ledger.json: every forecast, the date it was made, and its outcome once known (append-only)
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
- **Hype Meter:** pageviews start July 2015; the death tests use 60 people drawn at random from Wikidata (other article lists are hand-picked examples).
- **Body's Calendar:** daily US births end in 2014 (newer data sit behind CDC WONDER's form); FluNet coverage varies by country.
- **Restless Earth:** fires in Rajasthan (NASA FIRMS) switch on with a free key (see *Free keys*); GDACS alerts shown but not tested.
- **Orbit Traffic:** Launch Library 2 rate-limits scripts and NASA NeoWs needs a key, so launches come from SATCAT and asteroids from JPL's API.
- **Pop Song Evolution:** Spotify's audio-features API is closed to new apps; features stop in 2021.
- **Word Weather:** the Ngram corpus ends in 2022.
- **Breathe:** CPCB's portal blocks scripts, so Delhi uses the US Embassy monitor (public archive) and Udaipur uses the CAMS air-quality model, which can't see fireworks. With the free OpenAQ and FIRMS keys, CPCB monitors check both stand-ins and the stubble-fire test runs.
- **Monsoon to Plate:** IMD rainfall and Agmarknet prices need a free data.gov.in key (see *Free keys*); until then ERA5 reanalysis and WFP prices stand in. WFP's Udaipur market series stops in July 2023, so current local prices come from other Rajasthan markets.
- **Anti-Incumbency:** Lok Dhaba's download service didn't answer scripts; TCPD's GitHub has Lok Sabha only, to 2019 (no MLAs, no 2024). The close-election test matches seats by name, so seats redrawn in 1976 and 2008 are left out of next-election matches.
- Time-Cycles' red-noise spectral test is vendored unchanged in `shared/cycles.py` (commit noted there); turning points weren't carried over.
- **Udaipur's Lakes:** JRC's reservoir series ends in 2021 and doesn't include Pichola; water area isn't volume. The 2027 lake forecast resolves only when JRC publishes newer data.
