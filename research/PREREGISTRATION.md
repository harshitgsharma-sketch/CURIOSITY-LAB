# Expansion research plan and pre-registered hypotheses

Written on 2026-12-12, **before any of the new analyses below were run**. The only results already known when this
was written are the ones published on the site, plus feasibility probes that checked whether data *exist*
(row counts and years covered, not values). Hypotheses, directions and decision rules here are not edited after
results come in. Changes go in *Deviations* at the bottom with a reason. Results are written up in
[RESULTS.md](RESULTS.md).

Why bother: the site's standard is "test claims honestly against chance". Ten new analyses run by the same people
who chose the claims is a garden of forking paths. Writing down the direction, the test and the pass/fail rule first
is the cheapest protection against fooling ourselves, and the multiverse work (idea 4) checks the analytic choices
that remain.

Shared rules carry over from the README: base rates, fair nulls, no look-ahead, Holm within each page, bootstrap
intervals, "Can't be tested" when there are too few cases, headlines generated from numbers, seeded randomness.
**One-sided tests are used only where a direction is stated below. Every other test is two-sided.**

---

## Idea 1 · Myth Matrix: how much people talk about a claim vs whether it holds

**Question.** Are the beliefs people talk about most more likely, less likely, or just as likely to be true?

**Measurement.** "Belief" can't be measured in open data, so we measure *attention* and call it that on the page:
- **Books:** Google Books Ngram frequency (2000–2022 mean, case-insensitive) of one hand-chosen phrase per claim
  ("home advantage", "nervous nineties", "hot hand", "anti-incumbency", "Friday the 13th", "full moon" …).
- **Web:** mean daily English Wikipedia pageviews (2016 on) of the article that best covers the belief.
- Attention score = mean of the two z-scores of log attention (if one source is missing, the other alone).
- Phrases and articles are fixed in `projects/myths/phrases.py` **before** the attention numbers are seen.
  Claims with no sensible phrase are left out and listed.

**Truth score.** Holds up = 1, Partly holds = 0.5, Doesn't hold = 0. Can't be tested is left out.

**H1.1 (primary).** No association between attention and truth. Spearman ρ between attention score and truth
score, permutation p (10,000 shuffles), bootstrap interval. Prediction: |ρ| < 0.2 and interval spans 0.
This prediction is a null. If it comes out "Doesn't hold", that means talk is a poor guide to truth, which is the
point of the page. The verdict wording is generated from ρ and its interval.

**H1.2 (secondary).** Cricket and folk-calendar beliefs (moon, Friday 13th, nervous nineties) sit in the
"popular but doesn't hold" corner more often than claims from the science-flavoured dashboards (orbit, words,
earth trends). Fisher exact test on the 2×2 (folk vs other) × (doesn't hold vs holds/partly). Low power; reported
as descriptive if fewer than 8 claims per group.

**Threats.** Phrase frequency measures how often a concept is mentioned, not how many people believe it. Ngram
ends in 2022. Wikipedia titles are coarse (one article can cover several claims). We say all of this on the page.

---

## Idea 2 · Forecast ledger: predictions made before the data exist, scored when they arrive

**Design.**
- `forecasts/ledger.json` is append-only and committed. Each entry records: id, target, made-on date, data-to date,
  method, point forecast, 80% interval (numbers) or probability (yes/no), resolution date, and later the outcome
  and score.
- `run.py` adds a forecast only when there isn't already an open one for that target and period. A forecast is never
  regenerated or edited. Resolution is automatic once the source data cover the target period.
- **Hindcast first.** Each method is also run as if it had been made every past year, using only data available
  then, so its calibration can be judged today instead of in a year.

**Scoring.** Numbers: coverage of 80% intervals (should be about 80%) and the interval score (Gneiting & Raftery
2007). Yes/no: Brier score. Skill = 1 − score / score of a naive benchmark (last value or long-run average).

**Targets (≈ 8) and pre-registered hindcast hypotheses.**

| Target | Method | Benchmark | H (hindcast) |
|---|---|---|---|
| IPL next season: share of matches won by the toss winner | 50% ± binomial | same | Coverage 70–90% (the toss doesn't matter, so a coin-flip interval should be calibrated) |
| IPL next season: chasing-side win share | Trailing 5-season mean ± binomial + between-season spread | long-run mean | Skill > 0 is **not** expected (predict ≤ 0): chasing swings season to season |
| M6+ earthquakes worldwide next year (declustered) | Negative binomial fitted to trailing 30 years | Poisson | NB coverage closer to 80% than Poisson coverage (overdispersion) |
| Udaipur June–September rain next year | Climatology (trailing 30-year quantiles) | same | Coverage 70–90%. Secondary: adding March–May ONI (known before the monsoon) gives skill > 0 vs climatology. **Prediction: no skill** (spring ENSO predictability barrier) |
| Delhi Diwali PM2.5 ratio (Diwali ±3 days vs days 4–10 either side) | Trailing median and spread of past ratios | same | Descriptive only (≤ 8 past Diwalis) |
| Satellites catalogued as launched next year | Log-linear trend over trailing 5 years | last year's value | Skill > 0 (growth is persistent) |
| Wikipedia interest in Udaipur, Oct–Mar vs Apr–Sep | Trailing mean ratio ± spread | same | Coverage 70–90% |
| Incumbent MPs' re-election rate at the next Lok Sabha election | Trailing 4-election mean ± spread | long-run mean | Descriptive (resolves 2029; TCPD data end 2019, so 2024 can't be scored yet) |

**H2 (overall).** Across hindcast targets, pooled 80% interval coverage lies within 70–90%. Outside that range means
our intervals are over- or under-confident, and the page says which.

---

## Idea 3 · Connections: tests that need two dashboards' data

All four tests run on one page as one Holm family.

**C1 Monsoon → Lok Sabha incumbents (flagship).** Cole, Healy & Werker (2012, J. Dev. Econ.) found that ruling
parties lose votes in Indian *state* elections after rainfall shocks, mostly in the year before the vote. Does the
same hold for sitting *MPs*?
- Unit: state × election (Lok Sabha 1967–2019, 15 largest states by seat count). Outcome: share of recontesting
  incumbents who won.
- Exposure: ERA5 June–September rain at 2–3 points per state for the monsoon before the election (the same year
  when the poll is after October; otherwise the previous year), as departure from the state's 1971–2020 normal.
- **H3.1 (one-sided, primary).** A drier pre-election monsoon lowers incumbents' re-election rate *within the same
  election* (national waves removed). Statistic: weighted correlation (weights = recontests) between rain
  departure and re-election rate after subtracting each election's national mean. Null: shuffle rain across
  states *within each election*.
- **H3.2 (secondary, two-sided).** Extremes either way hurt: |departure| instead of departure.
- Expected effect: small. Honest prior: 40% that H3.1 passes Holm.

**C2 Is Delhi's autumn smog blown in from Punjab?** If stubble smoke is transported, days with north-westerly wind
should be dirtier than other days *during the burning season (Oct 15–Nov 30)*, more than they are in the
non-burning winter (Dec 15–Jan 31), when the same winds carry no smoke.
- Data: daily PM2.5 at the US Embassy (Breathe) and ERA5 dominant 10 m wind direction and mean speed at Delhi
  (Open-Meteo). NW = 270°–360°.
- **H3.3 (one-sided, primary).** Difference-in-differences: (NW − other, log PM2.5) in the burning season minus
  (NW − other) in Dec–Jan > 0. Null: swap season labels between whole years (block permutation by year keeps
  within-season autocorrelation), plus a circular-shift null on the wind series.
- **Confounder:** NW winds are also stronger winds. Repeat with wind-speed terciles as strata.

**C3 Fair-weather fans: does winning drive Wikipedia interest in IPL teams?**
- Data: daily pageviews of the 8 longest-running franchise articles (2016 on) and IPL results.
- Statistic: log views on the day after a match, minus the team's mean over the previous 7 days, for wins vs losses.
- **H3.4 (one-sided).** Wins draw more attention the next day than losses. Null: shuffle win/loss labels within
  team-season.
- Prediction: small positive effect (prior 55% pass).

**C4 How fast does attention to a disaster fade?** "People forget a disaster within a week."
- Data: excess daily views of the Wikipedia article *Earthquake* after each M7+ quake (USGS, 2016 on), excluding
  quakes with another M7+ in the previous 14 days.
- **H3.5.** Excess views decay as a power law rather than an exponential (lower AIC for the stacked curve), so a
  long tail remains. The "one week" claim: the share of 30-day excess views that falls after day 7. The claim holds
  if that share is under 20%.
- Exploratory, reported with its AIC difference.

---

## Idea 4 · Multiverse: how fragile is each verdict?

**Method.** Specification curves (Simonsohn, Simmons & Nelson 2020; Steegen et al. 2016). For each headline claim
we list the analysis choices a reasonable analyst could have made differently (thresholds, eras, sample filters,
comparison windows, strata), run every combination, and report:
- the share of specifications that give the same verdict direction and pass p < 0.05,
- the median effect and the range,
- **where the published choice sits** among all effects (percentile). If the headline spec is in the top 10%,
  the page flags "our headline choice is on the favourable side".

**Fragility label (fixed now).** Robust: ≥ 80% of specs agree in direction *and* significance with the published
verdict. Fragile: < 50%. In between: "Somewhat robust". For "Doesn't hold" verdicts, agreement means p ≥ 0.05 or the
opposite direction.

**H4.1.** Every "Holds up" verdict is Robust or Somewhat robust; none is Fragile.
**H4.2.** "Partly holds" verdicts are more fragile than "Holds up" ones (median agreement lower). Mann–Whitney,
one-sided. Low power, so reported descriptively if fewer than 5 of each.
**H4.3.** Published choices are not systematically favourable: the median percentile of headline specs among their
curves is between 30 and 70.

**Claims covered (target ≥ 15):** cricket toss (per format), home advantage, chasing trend, hot hand, nervous
nineties; incumbency re-election, sitting-MP advantage, margin; Breathe Diwali; Monsoon rain→food price;
Body weekend dip and Friday 13th; Earth Moon phase; Pop song length trend; Words "I vs we".

## Idea 5 · Time machine: when did a claim become true (or stop being true)?

**Method.** Re-run each covered claim on (a) expanding windows ending in each year, using only data to that year,
and (b) rolling 8-year windows ("is it true *in this era*?"). Verdict per window uses the same rule as the page
(raw p for windows, flagged as uncorrected).

**Pre-registered hypotheses.**
- **H5.1** IPL chasing advantage is larger in 2019–2026 than 2008–2018 (one-sided; widely claimed in the
  Impact-Player/dew era).
- **H5.2** Home advantage in Tests is larger since 2012 than in 2002–2011 (one-sided; commentators claim touring
  has got harder).
- **H5.3** The ODI toss advantage hasn't changed between those eras (two-sided null prediction).
- **H5.4** Sitting MPs' re-election rate shows no monotonic trend across 1967–2019 (block-trend test; two-sided
  null prediction).
- Each era test is a two-group permutation on matches (or elections) with Holm across H5.1–H5.4.

## Idea 6 · Same test, many worlds: hot hands and luck shares across domains

**Streaks.** One statistic everywhere: after a "high" outcome, how much does the *next* outcome exceed the unit's own
mean, compared with shuffling order **within unit-period blocks** (the lesson from the cricket review: shuffling a
whole career turns ordinary form into fake streaks).

| World | Unit / block | "High" | Prediction |
|---|---|---|---|
| Cricket batters (existing) | batter-year | 50+ (30+ T20) | No hot hand (already published) |
| IPL teams | team-season, Elo-adjusted residuals | a win | **No momentum** beyond Elo |
| Billboard artists | artist-decade | a top-10 hit | **Small positive** (Liu et al. 2018 find hot streaks in creative careers) |
| Earthquakes, raw catalogue | region (Flinn–Engdahl-like 10° cells) × decade | an M6+ month | **Strong positive** (aftershocks; a positive control) |
| Earthquakes, declustered | same | same | **None** (negative control: declustering removes the mechanism) |
| Monsoon (all-India) | whole series, 10-year blocks | above-normal year | **None** |
| Delhi PM2.5 | season | a "severe" day (>250 µg/m³) | **Strong positive** (weather persistence; a second positive control, labelled "persistence, not a hot hand") |

**H6.1 (method check, must pass).** Both positive controls are detected (p < 0.01) and the declustered negative
control is not (p > 0.05). If this fails, the atlas's other verdicts are not published.

**Luck shares.** Variance decomposition (observed spread − binomial spread) for: IPL, ODIs, T20Is, Tests (existing);
Lok Sabha incumbents' re-election rate across states within an election; Billboard artists' top-10 rate per
decade. **H6.2** Ordering prediction: luck share IPL > T20Is > ODIs > Tests (more luck in shorter formats), and
states differ more than chance in re-election (luck share < 70%).

## Idea 7 · "Shuffle the universe" (reader tool, no new hypotheses)

The browser replays the null world for a claim: coin flips for binomial claims (computed live from n and p₀),
stored null distributions (200 quantiles) for permutation claims. Correctness check: the share of simulated
values beyond the observed one must match the published p-value within simulation error (tested in
`tests/test_reader.py` for the stored quantiles).

## Idea 8 · Is Udaipur getting hotter? (new dashboard)

**Data.** ERA5 daily (Open-Meteo archive, 1950 on) at Udaipur: Tmax, Tmin, rain, mean humidity, max wet-bulb.
**Validation (fixed now):** NOAA GHCN-Daily station IN019261900 Udaipur Dabok (Tmax 2004–2025, Tmin 2016–2025) and
IN019260100 Udaipur city (daily rain 1901–1970). We report the daily correlation and bias of ERA5 against the
station. **Rule:** if ERA5's trend and the station's trend over their overlap disagree in sign, a temperature
claim can't be better than "Partly holds".

**Hypotheses** (trend tests use 5-year block shuffles; Holm across the page):
- **H8.1** "Summers are hotter than they used to be": April–June mean Tmax rises, 1950–2025 (one-sided).
- **H8.2** "Nights don't cool down any more": Tmin rises faster than Tmax, i.e. the diurnal range narrows
  (one-sided). Honest prior: uncertain. Rajasthan station studies find Tmax rising and Tmin mixed, so this may fail.
- **H8.3** "The heat comes earlier": the first day of the year with Tmax ≥ 40 °C moves earlier (one-sided).
- **H8.4** "Heatwaves are more frequent": days above the 1961–1990 April–June 95th percentile rise (one-sided).
- **H8.5** "Winters are milder": December–February mean Tmin rises (one-sided).
- **H8.6** "The monsoon has become more erratic": the spread of June–September totals is larger in 1988–2025 than
  in 1950–1987 (Levene test with a permutation null, one-sided).
- **H8.7** "Heavy-rain days are more common": days ≥ 64.5 mm (IMD's 'heavy rain') per monsoon rise (one-sided).
  Honest prior: ERA5 smooths extremes, so it may miss them. Checked against the 1950–1970 station overlap.
- **H8.8** "Humid heat is rising": the yearly maximum wet-bulb temperature rises (one-sided).
- **Lakes** ("a good monsoon fills Pichola and Fateh Sagar"): no open, scriptable lake-level series was found
  (Rajasthan WRD and India-WRIS dashboards are not scriptable). Listed as "Can't be tested".

## Ideas 9–10 · Guess first, shareable cards in Hindi, weekly refresh (reader features)

No hypotheses. Design commitments:
- Guess-first: the reader guesses (Holds up / Partly / Doesn't hold) and how sure they are (60/75/90%) before the
  verdict appears. The reader's Brier score and calibration stay in localStorage on their own device. No data
  leave the browser.
- Cards: drawn client-side on a canvas (1080×1080), with the claim, verdict, key number and link. Hindi version for
  every claim: Hindi verdict words, a Hindi claim title, and the same numbers.
- Weekly refresh: a GitHub Actions cron job rebuilds with cached data, resolves due forecasts, writes automatic
  "verdict changed" entries by comparing the new verdicts with the previous build, commits `site/data`, and deploys.

## Round 2 (written from 2026-12-29)

Same rules as above. Each block below is committed **before** the code that runs it; the commit that registered it is
named in brackets, and *Deviations* records anything changed afterwards. Round 2 adds to round 1 and never replaces its
results, including its failures.

### K · Official feeds behind free keys [registered in 4918b4e, before any keyed data were downloaded]

None of these can run until the owner adds the key. With no key the dashboards keep their stand-ins and these tests are
simply absent (not "Can't be tested"). Each K test forms its own Holm family on its page, so adding a key never changes
the corrected p-values of the tests already published.

**K1 · Stubble fires and Delhi's smog (Breathe, needs `FIRMS_MAP_KEY`).** Claim: "Crop fires in Punjab and Haryana drive
Delhi's post-monsoon smog." Fires: VIIRS (S-NPP) detections, nominal and high confidence, in the box 73.8–77.5 °E,
28.4–32.6 °N, 1 Oct–30 Nov each year from 2016. Smog: daily mean PM2.5 at the US Embassy monitor (18+ hours). Statistic:
for each season, the Pearson correlation between log(1 + fires on days t−1 and t−2) and log PM2.5 on day t, both with
the season's straight-line day-of-season trend removed; the mean over seasons. Null: within each season the fire series is
circularly shifted by a random lag of 10–50 days (keeps each series' own persistence), 5,000 draws, one-sided (greater).
Holds up: p < 0.05 and mean r ≥ 0.15. Partly holds: p < 0.05 with r < 0.15. Fewer than 6 usable seasons: Can't be tested.
Prediction: holds up.

**K2 · More fires in Rajasthan (Restless Earth, needs `FIRMS_MAP_KEY`).** Claim: "Fires are becoming more common in
Rajasthan." VIIRS (S-NPP) detections, nominal and high confidence, in the box 69.5–78.3 °E, 23.0–30.2 °N (the state's
bounding box, which includes edges of neighbouring states; said on the page), per complete calendar year from 2012. Test:
`block_trend` on log annual counts with 3-year blocks, one-sided (rising). Verdict by the site's usual rule. Fewer than 10
complete years: Can't be tested. Prediction: no clear trend (Partly holds at most).

**K3 · Are the air stand-ins good enough? (Breathe, needs `OPENAQ_API_KEY`; a check, not a claim).** (a) Udaipur: if any
PM2.5 monitor reports within 25 km of the city, compare its daily means with the CAMS model for Udaipur over shared days.
The model is called adequate if log-scale correlation ≥ 0.6 over ≥ 90 days; the median monitor/model ratio is shown.
If it is not adequate, both Udaipur air claims get a visible caution and the model stays the source (no swap of verdicts).
(b) Delhi: the same comparison between each CPCB monitor within 15 km of the US Embassy and the Embassy monitor; the Embassy
monitor is called representative if the median correlation ≥ 0.8.

**K4 · Is ERA5 a fair stand-in for IMD rain? (Monsoon to Plate, needs `DATA_GOV_IN_KEY`; a check).** IMD's
East Rajasthan June–September totals vs ERA5's Udaipur-and-Rajasthan points over the shared years: adequate if r ≥ 0.7.
Secondary: the page's headline test (monsoon departure vs next-year food prices) re-run with the IMD all-India departure
(mean of sub-division departures from their 1971–2000 normals, because the IMD table ends in 2017) over the shared years.
Reported next to the ERA5 result; it does not replace it. If the two disagree in sign, the page says so. Agmarknet mandi
prices are descriptive only (latest Udaipur and Rajasthan prices; the API gives one day at a time, so a series is logged
weekly from the first keyed build).

### R · Verdict-risk backlog [registered in 0103c25, before any of these were run]

General rule for this block: where a stricter method is the fairer test of an **existing** claim, it replaces the old
test in that page's Holm family and the old number stays in the claim's evidence line. A changed verdict is logged on
*What changed* and in the pull request with a before/after table.

**R1 · Close-election regression discontinuity (Anti-Incumbency #4).** New claim, joins the page's Holm family:
"A party that barely wins a seat is less likely to win it next time." Units: the top two parties in each Lok Sabha seat
at election t; running variable = the party's vote-share margin over the other (+ for the winner, − for the runner-up);
outcome = the same party wins the same seat (state + constituency name) at t+1. Pairs crossing a delimitation
(1971→1977 and 2004→2009) and the small 1985/1992 polls are excluded. Estimate: local linear fit on each side within
±5 points (uniform kernel); effect = jump at 0. Interval and p from 2,000 bootstrap resamples of seats (cluster =
seat), two-sided. Holds up: p < 0.05 after Holm and the effect ≤ −5 points; a positive jump is "Doesn't hold".
Bandwidths 2.5 and 10 points are shown as sensitivity, not tested. Secondary, descriptive: the same design for the
*candidate* (does a candidate who barely won stand and win again?). Prediction: a negative party jump (as in Uppal 2009).

**R2 · CPI-adjusted food prices (Monsoon #7).** Each commodity index is deflated by India's consumer price index
(World Bank FP.CPI.TOTL, annual, log-interpolated to months at mid-year) before the food-year change is taken.
The rain → price claims (`mo-food`, `mo-onion`, `mo-pulse`, `mo-rj-food`) are re-tested on these real prices, which
replace nominal prices in the Holm family; the nominal correlation stays in each evidence line. Same effect bar (r ≤ −0.3).
Prediction: verdicts unchanged or weaker (inflation swings were already partly handled by the neighbourhood version).

**R3 · Elo-adjusted home edge (Cricket #5).** For each decided match with a home side, the home side's pre-match Elo
win probability (ratings updated after each match, no home term, as in `analysis.elo`) is the expectation. Test:
Poisson-binomial z of home wins vs that expectation, two-sided, pooled over Tests, ODIs, T20Is and IPL. This replaces
the raw 50% test for `cr-home` in the cricket Holm family; effect bar: home wins exceed expectation by ≥ 3 points.
Prediction: holds up (smaller than the raw edge).

**R4 · Random notable deaths (Hype #3, #4).** Sample: Wikidata humans (Q5) with a date of death between 1 Aug 2016 and
30 Nov 2025, an English Wikipedia article and ≥ 40 sitelinks (queried half-year by half-year). From that list, sorted
by Wikidata id, 60 people are drawn with a seed fixed from the words "hype deaths random". The spike day is the
highest day within 0–3 days of the recorded death date (not the article's highest day ever). Same windows and
statistics as the published test (`hy-deaths`: lasting rise, sign test; `hy-fade`: spike size vs week-one share).
People with < 400 days before or < 370 days after in the data are dropped. The random sample **replaces** the
hand-picked list as the primary test for both claims; the hand-picked result stays as a secondary line.
Prediction: lasting rise smaller than in the hand-picked list.

**R5 · Matched songs weighted by year (Pop #5).** Each matched song gets weight = (charting songs in its debut year
and peak band) ÷ (matched songs in that year and band); peak bands 1–10, 11–40, 41–100. Weighted yearly medians
replace plain medians for `po-sadder`, `po-louder`, `po-minor`, `po-shorter`. Rule: each claim's published verdict
becomes the more cautious of the plain and the weighted versions (order: Holds up > Partly holds > Doesn't hold).

**R6 · Chart life and Billboard's rules (Pop #6).** Billboard's recurrent rules remove older songs from the lower
part of the chart, so `po-stickier` is re-run on **weeks in the top 25**, which those rules do not touch; same era
test. Published verdict = the more cautious of the two versions. Descriptive split at the rule and method changes
(Nov 1991 Nielsen SoundScan/BDS and recurrent rule; Feb 2005 digital sales; Feb 2013 streaming and YouTube).

**R7 · Hot-hand thresholds (Cricket #6, could flip `cr-hot`).** Re-run the batter hot hand with "big" = 100 (Tests,
ODIs) / 50 (T20s) and with each batter's own top 20% of innings, same within batter-year null. `cr-hot` changes from
Doesn't hold to Partly holds only if **all** alternative thresholds give p < 0.05 after Holm across the alternatives.

### A · Round 2 of the across-dashboard pages [registered in 0103c25]

**A1 · A better negative control for the Hot Hand Atlas (idea 6).** The declustered-quake control failed and stays
failed in RESULTS.md. Added beside it: **toss outcomes**, a physical coin flip. Units: each team's matches in a
season, in date order (IPL, T20Is, ODIs, Tests pooled); "high" = won the toss; outcome = won the next toss; null =
order shuffled within team-season, exactly the atlas's streak test. Its independence is guaranteed by the coin, not
by a modelling step, and it shares the real schedule's structure. H6.1b: both positive controls detected (p < 0.01)
**and** the toss control not (p > 0.05). If H6.1b passes, the atlas shows its streak verdicts under a "round 2"
label next to the round-1 failure; if it fails, they stay withheld. The declustered-quake control is still run and shown.

**A2 · A wider range for Udaipur's monsoon (idea 2).** The 30-year climatology caught only 59% of monsoons. Round-2
method, added as a new ledger target (`udaipur-rain-v2`) beside the old one (which stays): a log-normal predictive
interval from **all** monsoons since 1950 available at the time: exp(m ± t₀.₉,ₙ₋₁ · s · √(1 + 1/n)), where m and s are
the mean and SD of log rain. Prediction: backtest coverage 70–90%. No other variant will be tried.

### F · Locked 2027 Udaipur forecasts [registered in 0103c25; entries written to the ledger before 1 Jan 2027]

**F1 · First 40 °C day (`udaipur-first40`).** Day of the year when ERA5 at Udaipur first reaches 40 °C (the heat
dashboard's definition; a year with none by 30 June counts as day 182). Method: middle 80% of the last 30 years.
Prediction: backtest coverage 70–90%.

**F2 · Monsoon onset (`udaipur-onset`).** First day on or after 1 June when ERA5 rain at Udaipur is ≥ 1 mm and the
five days from it total ≥ 25 mm, with no 10-day spell under 5 mm in the 30 days after (a farmer's "onset that sticks");
31 August (day 243) if none. Method: middle 80% of the last 30 years. Prediction: coverage 70–90%. ERA5 smooths
rain, so this is ERA5's onset, not IMD's declared date; the page says so.

**F3 · Tourist-season interest.** Already on the ledger for 2027 (made 14 Dec 2026); left as it is, since the ledger
holds one forecast per target and period.

---

### L · Udaipur's lakes and water (new dashboard) [registered in cc741e5, before any lake series was analysed]

Feasibility probes only (which files exist, which lakes are covered, date range): JRC's reservoir water-extent tables
(`global-surface-water/Reservoirs/Extents2/<GDW_ID>.csv`, monthly 1984–2021, gap-filled `waterArea` and maximum
extent `mweArea`) cover **Fateh Sagar** (GDW 9561), **Udai Sagar** (19284), **Jaisamand** (1789) and **Rajsamand**
(1772), identified by the GeoTIFF masks' coordinates. **Pichola is not in the reservoir product**, so it can't be measured
this way; the page says so. Months with more than 5% of the lake unobserved (`ratioNoDataMwe` > 0.05) are dropped.

Fill = water area ÷ the lake's maximum extent. Post-monsoon fill = mean fill over October–November (needs ≥ 1 usable month).
Pre-monsoon fill = mean over April–May. Rain = June–September at Udaipur from Monsoon to Plate's ERA5 series (`udaipur_rain`), % departure from the 1971–2020 mean.

**L1 · "A weak monsoon leaves Udaipur's lakes low."** Spearman correlation between rain departure and post-monsoon fill,
lake-years pooled; null = shuffle years within each lake (10,000 times), one-sided (positive). Holds up: p < 0.05 after Holm
and ρ ≥ 0.3.

**L2 · "After a dry year the lakes take more than a year to recover."** Dry year = rain ≥ 20% below normal. For each lake
and each dry year, the post-monsoon fill the *following* year vs the lake's median post-monsoon fill in non-dry years.
Test: share of cases still below that median, one-sided binomial against 50%. Holds up: p < 0.05 after Holm and share ≥ 2/3.
Recovery time (monsoons until fill returns to the median) is shown descriptively.

**L3 · "Udaipur's lakes are shrinking."** Rank trend of post-monsoon fill by year (lakes averaged), `block_trend` with
5-year blocks, one-sided (falling). Verdict by the site's usual rule.

**L4 · "Summer leaves the lakes much lower than after the monsoon."** Within each lake-year, pre-monsoon fill vs the previous
post-monsoon fill; sign test, one-sided (lower). Holds up: p < 0.05 after Holm and median drop ≥ 10 points.

Holm across L1–L4. **Forecast F4** (`udaipur-lakes`): mean post-monsoon fill of the four lakes in 2027, middle 80% of the
last 30 years; it resolves only when JRC publishes data covering October–November 2027 (the current release ends in 2021),
and the ledger says so. Hindcasts start once 10 years of data exist (up to the last 30 are used). Hindcast prediction: coverage 70–90%.

### M · The monsoon chain [registered in cc741e5]

Chain: rain → food prices → rural demand → sector returns → elections. Each link is tested only where this repo has data;
the others are placeholders that say which repository will supply them. Holm across the tested links (M1, M2, M4).

- **M1 · rain → food prices:** the existing `mo-food` result (real prices, R2) is reused, not re-tested.
- **M2 · food prices → elections:** state-elections from Anti-Incumbency; x = the all-India real staple-price change over
  the food year before the election (Oct–Sep ending before polling), y = the state's sitting-MP re-election rate. Spearman,
  elections shuffled as whole units (every state in an election shares x), one-sided (negative: dearer food, fewer
  re-elected). WFP prices start 2001, so only 2004, 2009, 2014 and 2019 count: with 4 elections it is **Can't be tested**
  unless more data arrive — registered anyway so the rule exists.
- **M3 · food prices → rural demand:** placeholder for Automobiles (two-wheeler and tractor sales). No test.
- **M4 · rain → elections:** the existing Connections result `cx-monsoon-vote` (a dry monsoon before an election costs sitting MPs their seats) is reused, not re-tested.
- **M5 · rural demand → sector returns:** placeholder for Asset-Classes (FMCG, autos and rural-facing sector indices). No test.

### C · Cycle tests with Time-Cycles' red-noise test [registered in cc741e5]

`spectral_test(kind="ar1")` vendored from Time-Cycles (`cycles/stats.py` at 556844e, PR #3 branch), unchanged.
A single series counts as having a cycle only if a peak in the stated range clears the family-wise bar (Time-Cycles' strict rule); the claims below count such series.

C1 and C2 sit on different pages, so each is its own family of one test (Holm leaves it unchanged). They are added to their pages as claims but kept out of those
pages' existing Holm families, so no current verdict moves because a test was added. 1,000 surrogates, seeds fixed.

- **C1 · Word cycles (Word Weather #7):** yearly log-share series of each of the page's emotion and control words,
  1900–2022, first-differenced is **not** used (AR(1) surrogates on the detrended level). Claim: "word use moves in regular
  cycles". Count words with a family-wise peak at 8–40 years among the test's top four peaks; under the null about 5%
  would. One-sided binomial against 5%; 'Holds up' also needs at least a quarter of the words.
- **C2 · Flu calendar (Body's Calendar):** weekly flu positivity from WHO FluNet (weeks with ≥ 20 samples, gaps filled by
  linear interpolation up to 4 weeks; longer gaps end the series), 2012–2019 only (before COVID), for the page's six temperate
  countries and India. Claim: "flu comes back on a yearly calendar": a family-wise peak at 48–56 weeks. Prediction: the temperate
  countries hold up; India (tropical, with monsoon-season flu) is weaker. Counted, not pooled: k of 7 countries,
  one-sided binomial against 5%; 'Holds up' also needs at least 5 of 7.
- **C3 · Births rhythm (positive control):** US daily births 1994–2014 (CDC/SSA). A family-wise peak at 7 days (weekly) is
  expected; monthly totals (252 months), a peak at 11–13 months. Both should hold up. If either fails, the vendored test is
  mis-wired and the C1–C2 results are not reported.

## Readers round (2026-12-30): no new tests

The Hindi pages, reader questions, workshop and press pack add no hypotheses and change no verdicts. A reader-submitted claim that needs
a new test will be registered here, with its commit hash, before the test runs (see `reader/README.md`).

## Deviations

*(append-only: date, what changed, why)*

- **2026-12-13 · Idea 6, negative control failed.** Declustered M6+ earthquakes (Gardner–Knopoff) still showed a streak (p = 0.005),
  so by the rule above the atlas's streak verdicts are withheld and shown as exploratory. A calibration run added afterwards (200 synthetic
  streak-free worlds) shows the test itself has the right false-positive rate (about 5%), so the control, not the method, failed: declustered
  catalogues keep triggered sequences. We did **not** swap in a different control to rescue the verdicts.
- **2026-12-13 · Idea 3, effect bars.** The plan gave no minimum effect for 'Holds up'. Fixed before C1–C4 results were read: C1 ≥ 1 point of
  re-election per 10% of rain; C2 NW-wind excess ≥ 15%; C3 win–loss gap ≥ 5%; C4 needs only the share < 20%.
- **2026-12-13 · Idea 6, ordering rule.** The ordering prediction (H6.2) had no pass rule. Fixed before reading the luck shares: 'Holds up' = exact
  predicted order *and* IPL's and Tests' intervals don't overlap; 'Partly holds' = exact order only.
- **2026-12-13 · Idea 4, coverage.** The first multiverse run covered 17 claims but none with a 'Partly holds' verdict, which made H4.2
  untestable. Five 'Partly holds' claims were added to the coverage list (heat arriving earlier, humid heat, earthquake trend, Rajasthan
  food prices, previous-margin AUROC) *before* their multiverse results were seen. No claims were removed. Rolling windows for climate
  series were widened from 8 to 20 years because 8-year windows have too few years for the 5-year block test.
- **2026-12-14 · Idea 1, measurement detail (before any attention data).** Wikipedia titles are resolved through redirects before
  counting views. The phrase and article list, and the H1.2 folk and science groups, are fixed in `projects/myths/phrases.py`. H1.2's outcome
  is "above-median attention and Doesn't hold", tested one-sided (folk > science) with Fisher's exact test.
- **2026-12-14 · Idea 1, after data.** Following redirects (as pre-registered) sent "Anti-defection law" to "Parliamentary system", a much
  broader article. The rule was kept and the resolved title is shown on the page; dropping that one claim leaves the conclusion unchanged
  (checked; see research/RESULTS.md). A parsing bug that lost hyphenated phrases ("anti-incumbency", "wet-bulb") from the Ngram results was
  fixed. That was a code fix, not a choice of phrase.
- **2026-12-29 · Idea 2, pooled coverage (before any round-2 backtest ran).** The pooled claim "our 80% ranges are honest" keeps the
  round-1 targets only. The round-2 targets (A2, F1, F2) are judged one by one, so a new method can't rescue or sink the round-1 result.
- **2026-12-30 · R6, degenerate measure.** Most charting songs never reach the top 25, so the yearly *median* of weeks in the top 25 is 0
  in every year and the registered era test can't say anything (0 → 0). Changed to: the same era test on songs that reached the top 25
  (peak ≤ 25), weeks spent in the top 25. Decided on seeing the zeros, before any comparison between eras could be read.

- **2026-12-30 · C2, six countries, not seven.** FluNet has no United Kingdom series under the code `GBR` (the UK reports by nation),
  so the count is out of 6. The registered bar ("at least 5") was kept unchanged; the Body page's existing flu tests already ran without
  the UK. The code also needs a series to have 3 years (156 weeks) of unbroken data; every remaining country has 8 years (418 weeks).
- **2026-12-30 · Lakes L2, recovery wording.** The descriptive recovery time ("monsoons until fill returns to the median") counted the
  dry year itself as 0 when the lake never dropped below normal, which made the median misleading. The page now gives both numbers: how
  many dry lake-years stayed at normal, and the median recovery of the rest. The test and its verdict are unchanged.
