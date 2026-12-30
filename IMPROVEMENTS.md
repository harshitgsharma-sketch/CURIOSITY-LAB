# Critical review: what could make a verdict wrong or overstated

Each dashboard is reviewed after its first build, looking for three kinds of weakness, most important first:

1. **Wrong or overstated conclusions:** unfair nulls, look-ahead, overlapping samples, multiple testing, false precision.
2. **Too little evidence:** small samples, one measure where two are needed, no robustness checks.
3. **Missing context or usability.**

Priorities: **High** = the current verdict could be wrong or overstated. **Medium** = a meaningful extra test or context. **Low** = nice to have, or blocked by data.

Status: ✅ done · ⏳ backlog · ⛔ blocked (data not available)

Before → after numbers for every change that moved a finding are on the site's *What changed* page.

## Shared toolkit

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| S1 | Unit tests for every shared statistic (binomial, permutation, Holm with NaNs, block shuffles, luck share on lottery vs skill leagues) | High | ✅ |
| S2 | Seeds from `hashlib`, never `hash()`, so rebuilds are identical | High | ✅ |
| S3 | Empirical p-values use the +1 correction (never report p = 0 from 1,000 shuffles) | High | ✅ |
| S4 | Per-dashboard glossary files instead of one shared list, once there are several dashboards | Low | ⏳ |
| S5 | **Weekly refresh froze the site** (21 and 28 Dec): `ubuntu-latest` moved to 26.04, which has no Python 3.9. Pin the runner and Python 3.12, test before publishing, open an issue when a scheduled refresh fails, run tests on every PR | High | ✅ |
| S6 | Official feeds behind free keys (`shared/official.py`): read from secrets or environment, skip cleanly without them, never logged | Medium | ✅ (keys pending) |

## Dashboard 1 · Luck or Skill? (cricket)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **Hot hand null shuffled whole careers.** A batter's rise and decline makes consecutive innings alike, which a career shuffle destroys, so normal form looked like a hot hand (+0.7 runs, p < 0.001). Shuffle within each batter-year instead | High | ✅ verdict changed: Partly holds → Doesn't hold (p = 0.62) |
| 2 | **Nervous nineties measured per run.** Batters slow down near 100, which lowers the per-run dismissal rate even if every ball is as risky as usual. Measure dismissals per ball faced (parser now records balls faced per 10-run band) | High | ✅ verdict unchanged (0.79× → 0.81×) |
| 3 | **Clutch test is biased by selection.** Picking games with a close margin pulls them towards 50/50, so "favourites win fewer close games than ratings predict" is partly automatic. Add a test that doesn't suffer from it: does a team's close-finish record repeat next season? | High | ✅ correlation +0.06 (−0.14 to +0.24) |
| 4 | **False precision in the latest IPL season.** A single 10-team season printed as "100% luck". Report it against coin flips (p-value) instead | High | ✅ |
| 5 | **Home advantage vs team strength.** Pooled home win rate could reflect who plays at home most. Within-team home-vs-away tables are shown (10 of 11 full members better at home in ODIs); add an Elo-adjusted home edge | Medium | ✅ R3: home sides win +8.1 points more than pre-match Elo predicts (z = 12.5); verdict unchanged (Holds up) |
| 6 | **Big-score thresholds (50 / 30) are a choice.** Re-run the hot hand with 100 / 50 and with player-relative thresholds (top 20% of own innings) | Medium | ✅ R7: 100 / 50 gives +0.0 runs (p = 0.49), own top 20% +0.1 (p = 0.24); still Doesn't hold |
| 7 | **Wicket clustering mixes two stories.** "One brings two" and "new batters are vulnerable / play themselves in" give the same signal. Split by batting position of the incoming batter (top order vs tail) | Medium | ⏳ |
| 8 | **Luck share in internationals depends on the schedule.** Strong teams play each other more in some years. Re-weight by opponent (simulate from schedule-aware Elo talents) | Medium | ⏳ |
| 9 | **Impact Player rule has only 4 post-rule seasons.** p from 126 season splits; the smallest possible p is 0.008, and Holm needs more. Re-check each season; add the 2024 SA20/ILT20 (no rule) as extra controls if Cricsheet adds them | Medium | ⏳ |
| 10 | **Dew / day-night.** Cricsheet has no start times; would need another fixture source (e.g. ESPNcricinfo schedules) — only from an official, scriptable source | Low | ⛔ |
| 11 | Women's internationals and WPL as a parallel set of tests | Low | ⏳ |
| 12 | Toss in Tests (54%, p = 0.02 before correction): check whether it is concentrated at particular venues or eras before treating it as a finding | Medium | ⏳ |

### Known data gaps

- **Afghanistan men's matches are withheld by Cricsheet** (policy since 2026); every international test excludes them.
- Cricsheet coverage starts around 2002 for ODIs/Tests and 2005 for T20Is, so "since records began" means since then.
- Venue → home country is mapped by hand from the city; one venue name in the T20I data stays unmapped and is reported.

## Dashboard 2 · Hype Meter (Wikipedia pageviews)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **Weekend test was two-sided and ran the wrong way.** Weekends are slightly *busier* overall; only desktop drops. Make the test one-sided in the claim's direction and show desktop vs mobile | High | ✅ verdict changed: Partly holds → Doesn't hold |
| 2 | **Anniversary effect needs a placebo.** Run the identical test 100 days later | High | ✅ placebo ×0.98 (no bump) |
| 3 | **Death list chosen with hindsight.** Famous deaths are picked because they spiked; a random sample of notable deaths (Wikidata date of death) would be fairer | Medium | ✅ R4: 60 people drawn at random from 1,031 Wikidata deaths (2016–2025). Lasting rise ×1.3, higher for 44 of 59: **Doesn't hold → Holds up**. Hand-picked list kept as a secondary line (×1.2, 20 of 33) |
| 4 | **Spike = highest day** can pick a non-death event for long-lived celebrities; use known death dates from Wikidata | Medium | ✅ R4: the spike is the highest day within 0–3 days of the Wikidata death date |
| 5 | Wikipedia-wide traffic drift (apps, AI answers) is divided out with the aggregate series; check with a matched set of living people instead | Medium | ⏳ |
| 6 | Hype cycle shapes are descriptive only; a fair test would need a defined null (e.g. random-walk attention) | Low | ⏳ |

## Dashboard 3 · The Body's Calendar (US births, WHO FluNet)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **Reference days could be holidays.** A holiday among the "same weekday nearby" days distorts the usual level; skip holidays and special dates when building the reference | High | ✅ holiday dip 31% → 34%; others unchanged |
| 2 | **Friday the 13th vs any 13th.** Show other 13ths as a control so the effect isn't just "the 13th" | High | ✅ (−5.7% vs −1.9%) |
| 3 | **Flu peaks depend on testing volumes.** Use positivity (positive ÷ tested), not counts, and require 20+ specimens a week | High | ✅ |
| 4 | **Births data stop in 2014.** Newer daily counts sit behind CDC WONDER's interactive form; scheduling (and the weekend dip) may have changed since | Medium | ⛔ |
| 5 | India: FluNet coverage is thin and comes from a few sentinel labs; repeat with state-level IDSP data if a scriptable source appears | Medium | ⛔ |
| 6 | Explain the effects: caesarean/induction share by weekday (CDC natality microdata) | Low | ⏳ |
| 7 | Flu calendar tested against red noise (round 2 C2), with births as a positive control (C3) | Medium | ✅ 4 of 6 countries (US, Canada, South Africa, Chile; not Australia, India): Partly holds. Births control passed (7-day and 12-month cycles found) |

## Dashboard 4 · Restless Earth (USGS, GDACS)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **Aftershocks fake timing patterns.** Remove them (Gardner–Knopoff) before every timing test | High | ✅ |
| 2 | **Trend near a magnitude cut-off.** Magnitude scales changed (mb/Ms → Mw); re-test at M6.5+ | High | ✅ drift +0.28 → +0.23 (p = 0.11) |
| 3 | **Untested explanation in a takeaway** ("M5 rises because of more seismometers") | High | ✅ reworded as a possibility |
| 4 | Declustering method is a choice; repeat with Reasenberg or nearest-neighbour declustering | Medium | ⏳ |
| 5 | Moon test uses mean phase; use actual tidal stress at each epicentre (some studies find small effects for shallow thrust faults) | Medium | ⏳ |
| 6 | Wildfires (NASA FIRMS) need a personal API key. Code ready and pre-registered (K2: fires in Rajasthan); runs once `FIRMS_MAP_KEY` is set | Low | ⛔ → waiting for the owner's key |
| 7 | GDACS alert criteria changed over time, so disaster-frequency trends aren't tested | Low | ⛔ |

## Dashboard 5 · Orbit Traffic (CelesTrak, JPL, SILSO)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **"Junk" left out dead satellites.** Count everything not working | High | ✅ 42% → 50.5%: Doesn't hold → Partly holds ("about half") |
| 2 | **Asteroid counts measure telescopes.** Test only ~1 km+ asteroids, which surveys have essentially fully catalogued since 2000 | High | ✅ no rise (p = 0.83) |
| 3 | **Sunspots vs re-entries: both series wave slowly**, so an ordinary correlation test overstates confidence. Use circular-shift nulls that keep each series' rhythm | High | ✅ p = 0.04, fails correction |
| 4 | Re-entry rate depends on altitude mix (Starlink flies low by design); restrict to objects launched before 2019 | Medium | ⏳ |
| 5 | Public catalogue omits some classified objects and all debris under ~10 cm (ESA estimates ~1 million pieces over 1 cm) | Low | ⛔ |
| 6 | Launch outcomes (failures) need Launch Library 2, which rate-limits scripts on its free tier | Low | ⛔ |

## Dashboard 6 · Pop Song Evolution (Billboard Hot 100, Spotify features)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **Significant change in the wrong direction counted as partial support** (chart life fell, not rose). Verdicts now check direction | High | ✅ Partly holds → Doesn't hold |
| 2 | **Songs within a year aren't independent.** Era tests reshuffle whole years; trend tests shuffle 5-year blocks | High | ✅ |
| 3 | **Untested explanation in wording** (album weeks flooding the chart) replaced with a measured count | High | ✅ |
| 4 | Remastering makes old songs louder on Spotify, shrinking the loudness gap; use original-release loudness where available | Medium | ⛔ |
| 5 | Audio match rate is lower for 1950s–60s songs; check results on matched songs only, weighted by year | Medium | ✅ R5: weighted by year and chart peak; sadder, louder, minor and shorter all unchanged (Holds up) |
| 6 | Billboard's recurrent rules (removing old songs) changed in 1991 and later; split chart-life results at each rule change | Medium | ✅ R6: weeks in the top 25 for songs that reached it, 11.5 → 5.7 (p < 0.001); same verdict. Rule-change split shown as a table |
| 7 | Spotify's audio-features API is closed to new apps, so songs after 2021 have no features | Low | ⛔ |

## Dashboard 7 · Word Weather (Google Books Ngram)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **'OK' is mostly abbreviations.** Use 'okay' alone | High | ✅ crossover 1969 → 1996 |
| 2 | **Corpus mix changes over time.** Use ratios to a control group (everyday nouns; 'we' for 'I') instead of raw shares | High | ✅ |
| 3 | **Year-to-year values aren't independent.** Trend nulls shuffle 5-year blocks | High | ✅ |
| 4 | Bigram ('all right') and unigram ('okay') shares are relative to different totals; compare with a bigram control too | Medium | ⏳ |
| 5 | Emotion word list is short and hand-picked; use a standard lexicon (e.g. NRC/WordNet-Affect) and a random-word placebo distribution | Medium | ⏳ |
| 6 | Fiction-only corpus to separate genre shifts from language change ('I' vs 'we') | Medium | ⏳ |
| 7 | Word "cycles" need many words and a red-noise cycle test (Time-Cycles method) | Low | ✅ C1: Time-Cycles' red-noise test vendored (`shared/cycles.py`); 0 of 40 words have a cycle that beats red noise: Can't be tested → **Doesn't hold** |

## Dashboard 8 · Breathe (Delhi PM2.5, OpenAQ archive)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **Diwali falls in a worsening season.** Compare with days 4–10 on *both* sides (cancels a steady rise) and run the same test on random Oct–Nov evenings | High | ✅ placebo ×0.90 vs Diwali ×1.4 |
| 2 | **"No" for an underpowered trend.** Eight years can't rule a decline in or out; say "not proven" | High | ✅ |
| 3 | **Missing hours.** Daily means need 18+ hourly readings; Diwali windows with gaps are dropped (6 of 9 Diwalis usable) | High | ✅ |
| 4 | One monitor only. Add CPCB stations (needs the OpenAQ v3 API key or CPCB's portal, which blocks scripts). Code ready (K3: CPCB monitors check the Embassy monitor and Udaipur's model); runs once `OPENAQ_API_KEY` is set | Medium | ⛔ → waiting for the owner's key |
| 5 | Separate stubble smoke from winter inversions with fire counts (NASA FIRMS key) and wind direction. Code ready and pre-registered (K1, detrended within season, shifted-fire null); runs once `FIRMS_MAP_KEY` is set | Medium | ⛔ → waiting for the owner's key |
| 6 | Weather adjustment (wind speed, boundary-layer height from ERA5) before testing the trend | Medium | ⏳ |

## Dashboard 9 · Monsoon to Plate (ERA5 rain, WFP prices, NOAA ONI)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **Price index threw away most years** (needed all 12 foods every year) | High | ✅ 9 → 25 monsoons |
| 2 | **Markets enter and leave the panel.** Remove each market's own level before averaging (fixed-effects index) | High | ✅ |
| 3 | **General inflation swings** (e.g. 2009–13) can mask or fake a rain effect; show a version against each year's 5-year neighbourhood | High | ✅ (−0.07) |
| 4 | "No" for correlations whose interval includes zero → "Uncertain" | High | ✅ |
| 5 | Use IMD's official subdivision rainfall and Agmarknet mandi prices (data.gov.in key). Code ready (K4: IMD checks ERA5; Udaipur mandi prices logged weekly); runs once `DATA_GOV_IN_KEY` is set | Medium | ⛔ → waiting for the owner's key |
| 6 | Crop-specific rain: kharif-region rain for rice and pulses, Maharashtra/Karnataka rain for onions | Medium | ⏳ |
| 7 | Adjust for overall CPI so results reflect relative food prices | Medium | ✅ R2: prices divided by India's CPI. All-India staples p = 0.13 (Doesn't hold, as before); Rajasthan p = 0.02 (Partly holds, as before) |
| 8 | **The monsoon chain** (rain → food prices → rural demand → sector returns → elections), round 2 M | Medium | ✅ table on Connections: rain → food (Doesn't hold all-India, Partly in Rajasthan), rain → votes (Doesn't hold); food → votes can't be tested (4 elections with price data); rural demand and sector returns are plug-in points (`projects/connections/chain.py`) waiting for Automobiles and Asset-Classes series that neither repo has yet |

## Dashboard 10 · Anti-Incumbency Index (TCPD Lok Dhaba, Lok Sabha)

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **Seat strength mixed into the incumbency effect.** Compare within seats the party already holds: sitting MP vs new face | High | ✅ +24 → +9 points (still an advantage) |
| 2 | **Party waves.** Every group comparison is made within party-state-election (or state-election) groups, with label shuffles inside them | High | ✅ |
| 3 | **Takeaway misread the gap** ("about as often" for +24 points); generated from the verdicts now | High | ✅ |
| 4 | Ticket denial is itself selective (parties drop MPs likely to lose); a close-election regression-discontinuity design would remove that bias | Medium | ✅ R1: new claim `in-rd`: narrow winners re-won the seat 8 points less often than narrow losers (−16 to +1), p = 0.07: Doesn't hold |
| 5 | Constituency names changed with the 2008 delimitation; use TCPD's constituency IDs for seat matching | Medium | ⏳ |
| 6 | State assemblies (MLAs) — where anti-incumbency is usually claimed — and the 2024 election need Lok Dhaba's download service | Medium | ⛔ |

## Dashboard 11 · Is Udaipur Getting Hotter? (ERA5, NOAA GHCN)

- **Reanalysis, not a thermometer.** ERA5 is a model reconstruction on a ~30 km grid. It is checked against the Dabok airport station:
  daily highs correlate 0.97 with a −1.4 °C bias, and the two agree on the direction of the summer trend over their overlap. A
  pre-registered cap limits any temperature verdict to "Partly holds" if the station trend disagrees in sign.
- **Rain is smoothed.** ERA5 gives about 81% of the city gauge's monsoon total and far fewer 64.5 mm days, so the heavy-rain claim tests
  the *trend* in ERA5's own heavy days, not their count.
- **Lake levels can't be tested.** No scriptable open series exists for lake *levels*. ✅ Water *areas* from JRC's Landsat series now
  have their own page (Udaipur's Lakes, below); Pichola still isn't covered.

## Dashboard 12 · Udaipur's Lakes (JRC Global Surface Water, ERA5)

Built in round 2 (registered as L1–L4 in cc741e5 before any lake series was analysed).

| # | Improvement | Priority | Status |
|---|-------------|----------|--------|
| 1 | **Pichola is missing.** It isn't in Global Dam Watch, so JRC publishes no reservoir series for it. Measure it from JRC's monthly water rasters (`downloads2021/monthly2021/`, tile 70E_30N) with a small GeoTIFF reader | High | ⏳ |
| 2 | **Area is not volume.** A steep-sided lake can lose a lot of water before its surface shrinks; add a level–area curve if the Water Resources Department publishes one | Medium | ⛔ |
| 3 | **Feeder channels.** Fateh Sagar and Udai Sagar are topped up from other reservoirs, which weakens the link to local rain; test the catchment's rain (Banas/Berach upstream) instead of the city's | Medium | ⏳ |
| 4 | **Data end in 2021.** JRC's reservoir release stops in December 2021; the 2027 forecast resolves only when JRC publishes newer data. Check yearly | Medium | ⏳ |
| 5 | **Dry years cluster** (1997–2002), so L2's cases aren't independent; a block bootstrap over dry spells would be fairer | Medium | ⏳ |

## Across dashboards (Connections, Hot Hand Atlas, Robustness, Forecast Ledger, Myth Matrix)

- **Pre-registered.** Hypotheses, effect bars and pass rules are in `research/PREREGISTRATION.md`; every change made after seeing data is
  logged there under *Deviations*. Results, including failures, are in `research/RESULTS.md`.
- **Atlas control failed.** Declustered earthquakes still show streaks, so all streak verdicts are withheld (Can't be tested). The test is
  calibrated on synthetic streak-free data; the likely fault is residual aftershock clustering in the control.
  ✅ Round 2 (A1): a coin-toss negative control (does winning the toss predict winning the next toss?) found no streak (p = 0.94), so the
  streak verdicts are now published under a "round 2" label: hit-makers' streaks Holds up; cricket momentum and monsoon runs Doesn't hold.
  The round-1 quake control is still shown as failed.
- **Robustness covers 22 claims, not all.** Claims chosen for coverage across dashboards and verdicts; five 'Partly holds' claims were
  added before their results were seen (logged deviation). Only 5 'Partly holds' claims leaves H4.2 underpowered.
- **Myth Matrix measures talk, not belief.** One phrase and one Wikipedia article per claim, fixed in advance. Following redirects mapped
  "Anti-defection law" to the broader "Parliamentary system"; dropping it leaves the conclusion unchanged.
- **Forecasts.** Ranges come from simple, stated methods so that they can be audited; the backtests show where they fall short (Udaipur
  rain ranges too narrow; satellite trend worse than persistence).
  ✅ Round 2 (A2, F1, F2): a log-normal range from every monsoon since 1950 catches 81% of monsoons in backtest (the old 30-year range: 62%
  over the same years); new targets for Udaipur's first 40 °C day (70%) and monsoon onset (74%). 2027 forecasts are locked in the ledger.

## Readers (Hindi, reader questions, workshop, press): no new statistical tests

| # | Item | Status |
|---|---|---|
| 1 | **Hindi hub** (`site/hi.html`): every claim with its Hindi title and verdict, Udaipur and Rajasthan first; `claim.html?lang=hi` shows the Hindi title, verdict and a Hindi lead, details in English. 28 missing Hindi titles added (all claims now have one) | ✅ |
| 2 | **Share card sizes:** square 1080×1080 (chat, Instagram) and tall 1080×1920 (WhatsApp status), both in English or Hindi | ✅ |
| 3 | **Reader-submitted claims:** GitHub issue form, optional no-account form link (empty until the owner sets one), `reader/triage.json`, monthly "You asked, we tested" (`site/asked.html`, latest month on the hub). The build refuses triage text that looks like an email or phone number | ✅ (no entries yet) |
| 4 | **Workshop "Can you beat chance?"** (`workshop/`, `site/workshop/`): 90-minute plan, facilitator notes, printable cards and score sheet, 12-slide deck, fixed quiz set (`quiz.html?set=workshop`, or `?ids=`) | ✅ |
| 5 | **Press pack** (`press/`): five Udaipur findings, Hindi and English drafts for Rajasthan Patrika and Dainik Bhaskar. Drafts only, not sent | ✅ drafts |
| 6 | **Hindi detail pages:** takeaways, evidence and charts are still in English. Translating generated text means translating templates in every project; left for later | ⏳ |
