# Results of the pre-registered expansion (December 2026)

Every hypothesis below was written into [PREREGISTRATION.md](PREREGISTRATION.md) before its data were analysed. Changes made after
seeing data are listed there under *Deviations*, with reasons. Numbers here are from the build of 14 December 2026; the live pages
regenerate them on every build, so small differences after a data refresh are expected.

## What was predicted and what happened

| Idea | Hypothesis | Predicted | Result | Came true? |
|---|---|---|---|---|
| 1 Myth Matrix | H1.1 attention vs truth | no link (\|ρ\| < 0.2, interval spans 0) | ρ = +0.30 (−0.02 to +0.60), p = 0.07, 37 claims | **Partly**: not significant, but a moderate positive link can't be ruled out |
| 1 | H1.2 folk beliefs are the popular myths | folk > science | 1 of 12 vs 1 of 12, p = 0.76 | No |
| 2 Forecasts | 80% ranges honest (pooled) | coverage 70–90% | 68% (115 of 168) | No, just under: ranges slightly overconfident |
| 2 | IPL toss: coin-flip range | coverage 70–90% | 73% over 11 seasons | Yes |
| 2 | IPL chasing: no skill over long-run average | skill ≤ 0 | −12% | Yes |
| 2 | M6+ quakes: negative binomial better calibrated than Poisson | NB closer to 80% | 74% vs 58% | Yes |
| 2 | Udaipur monsoon: climatology range honest | coverage 70–90% | 59% over 69 monsoons | **No**: the 30-year range is too narrow for Udaipur's swings |
| 2 | Spring El Niño adds no skill to Udaipur rain | no skill | −2%, p = 0.22 | Yes (spring predictability barrier) |
| 2 | Satellites: exponential trend beats "same as last year" | skill > 0 | −37% | **No**: launch growth is too lumpy to extrapolate |
| 2 | Udaipur tourist-season interest | coverage 70–90% | 83% over 6 years | Yes |
| 3 Connections | C1 dry monsoon hurts sitting MPs | positive link | r = −0.02, p = 0.60 (203 state-elections) | No |
| 3 | C2 stubble-season north-westerlies dirtier | ≥ 15% extra | +20%, p = 0.11 (10 seasons) | Not proven (right size, too few seasons) |
| 3 | C3 fans read more after wins | ≥ 5% gap | +30% gap, p < 0.001 | **Yes** |
| 3 | C4 quakes forgotten within a week | < 20% after day 7 | 49% (28–67%) | No: attention lingers, fading like a power law |
| 4 Multiverse | H4.1 no 'Holds up' verdict is fragile | none fragile | 0 of 9 fragile | Yes |
| 4 | H4.2 'Partly holds' more fragile | lower agreement | 83% vs 42% median, not significant with 5 claims | Not proven |
| 4 | H4.3 published choices not cherry-picked | median rank 30–70% | 48% | Yes |
| 5 Time machine | H5.1–H5.4 era shifts (chasing, home, toss, incumbency) | per table | all "no change" | 2 of 4 as predicted (toss and incumbency were predicted null) |
| 6 Hot Hand Atlas | streaks across domains | see table | negative control failed → streak verdicts withheld | Test calibrated (5.7% false positives at 5%); verdicts withheld as pre-registered |
| 6 | Luck order IPL > T20I > ODI > Test | that order | 92%, 59%, 45%, 65% | No: Tests sit between T20Is and IPL |
| 8 Heat | H8.1–H8.8, eight warming/wetting claims (one-sided) | all rise | Holds up: narrowing day–night gap, milder winters. Partly: earlier 40 °C days, humid heat. Doesn't hold: hotter summer afternoons, more scorching days, more erratic or heavier monsoon | 2 of 8 fully, 2 partly |

## Round 2 (December 2026)

R, A and F were registered in `0103c25`, L, M and C in `cc741e5`, each before it was run; deviations are logged in PREREGISTRATION.md. Round 1's rows above are unchanged:
a round-2 result sits beside a failure, it doesn't replace it.

| Item | Hypothesis | Predicted | Result | Came true? |
|---|---|---|---|---|
| R1 Incumbency | close-election RD: does a narrow win help the party hold the seat? | negative jump | −8 points (−16 to +1), p = 0.07; −10 and −8 at 2.5- and 10-point windows | Right sign, not proven. New claim `in-rd`: Doesn't hold |
| R2 Monsoon | food prices relative to CPI | verdicts unchanged or weaker | all-India p = 0.13 (nominal correlation −0.22 → real −0.24); Rajasthan p = 0.02 | Yes: no verdict changed |
| R3 Cricket | home edge over pre-match Elo | holds up, smaller than raw | +8.1 points (z = 12.5) vs raw 58% | Holds up; not smaller than the raw edge |
| R4 Hype | random notable deaths | lasting rise smaller than hand-picked | ×1.3 (×1.1–×1.7), 44 of 59 higher vs hand-picked ×1.2 | **No**: the random sample shows a slightly bigger, clearer rise. `hy-deaths` **Doesn't hold → Holds up** |
| R4 | fade: bigger spikes fade faster | — | +0.17, p = 0.19 | Doesn't hold (as before) |
| R5 Pop | matched songs weighted by year | verdicts unchanged | sadder, louder, minor, shorter all unchanged | Yes |
| R6 Pop | chart life in the top 25 | — | 11.5 → 5.7 weeks, p < 0.001 (after a deviation: the registered top-25 median was all zeros) | `po-stickier` stays Doesn't hold (songs got less sticky) |
| R7 Cricket | hot hand with other big-score definitions | — | 100/50: +0.0 runs (p = 0.49); own top 20%: +0.1 (p = 0.24) | `cr-hot` stays Doesn't hold |
| A1 Atlas | coin-toss negative control | no streak | p = 0.94 on 17,018 team-tosses | **Yes**: streak verdicts published under round 2. Hit-makers Holds up; cricket momentum, monsoon runs Doesn't hold |
| A2 Forecasts | log-normal range from all monsoons | coverage 70–90% | 81% over 47 monsoons (the 30-year range: 62% over the same years) | Yes |
| F1 | first 40 °C day | coverage 70–90% | 70% over 47 years | Yes, at the edge |
| F2 | monsoon onset that sticks | coverage 70–90% | 74% over 47 monsoons | Yes |
| L1 Lakes | weak monsoon, low lakes (ρ ≥ 0.3) | positive link | ρ = +0.08, p = 0.16 (152 lake-years) | **No**: one monsoon barely predicts October–November fill; the city lakes are topped up by feeders |
| L2 | still low a year after a dry monsoon (≥ ⅔) | slow recovery | 26 of 44 (59%), p = 0.15; 17 of 44 never dropped below normal, the rest took a median of 6 monsoons | Not proven; the 1997–2002 run of dry monsoons dominates |
| L3 | lakes shrinking | falling trend | 93% → 87%, rank trend −0.21, p = 0.29 | No |
| L4 | big summer drawdown (≥ 10 points) | lower by April–May | 120 of 131 lower, median 9 points | Partly: real but just under the size bar |
| F4 | lake-fill forecast range | coverage 70–90% | 64% over 28 years | **No**: the range is too narrow for drought years. 2027 forecast locked anyway: 80% full (27–94%), resolves when JRC publishes |
| M chain | rain → food → demand → markets → votes | test what the data allow | M2 food prices → votes can't be tested (4 elections with price data); M3, M5 wait for Automobiles and Asset-Classes data | As registered: a table, no overall verdict |
| C1 Words | word use moves in cycles | ≈ 5% by chance | 0 of 40 words | Yes (the null): `wo-cycles` Can't be tested → Doesn't hold |
| C2 Flu | yearly flu calendar (≥ 5 countries) | temperate yes, India weaker | 4 of 6 (US, Canada, South Africa, Chile); not Australia or India; p < 0.001 | Partly: India as predicted, Australia not. The UK has no FluNet series under GBR (deviation) |
| C3 | births positive control | both found | 7-day and 12-month cycles found | Yes: the vendored test works |

The pooled round-1 forecast claim keeps its round-1 targets (68%, 115 of 168), as registered.

**Locked 2027 forecasts for Udaipur** (ledger, made 29 December 2026): June–September rain 500 mm (303–828); first 40 °C day: day 117,
about 27 April (day 97–131, 7 April–11 May); monsoon onset: day 196, about 15 July (day 172–243, 21 June–31 August). Already locked on 14 December: tourist-season interest for April 2027–March 2028, 1.05× (0.91–1.19).

## The five findings worth remembering

1. **Udaipur's nights and winters are warming faster than its afternoons.** The day–night gap is shrinking (p = 0.003); winter nights
   are warmer (p = 0.007). Summer afternoons have not risen significantly. ERA5 agrees with the Dabok airport station (correlation 0.97).
2. **Our own forecast ranges are about right but a little overconfident (68% vs 80%).** Most of the shortfall is Udaipur's monsoon, which
   swings more than the last 30 years suggest.
3. **No 'Holds up' verdict on the site hinges on one analysis choice.** Across 22 claims and hundreds of re-runs, the published versions
   sit mid-curve (median rank 48%).
4. **Talk is a weak guide to truth.** More-discussed beliefs held up slightly more often, but not significantly.
5. **IPL fans really do read about their team after a win** (+30% vs after a loss), while a big earthquake's attention lingers for weeks.

## Honest failures

- The Hot Hand Atlas's negative control (declustered earthquakes) still showed streaks (p = 0.005), so all streak verdicts are withheld,
  as the pre-registration required. A synthetic check shows the test itself is calibrated. Most likely the declustering leaves some
  aftershock clustering behind. That is a fault in the control, but swapping in a friendlier control after the fact would be p-hacking.
- Two forecast methods failed their own pre-registered bar (Udaipur rain coverage; satellite trend skill). They stay on the ledger.
- TCPD data end at 2019, so the 2024 Lok Sabha result is missing from the incumbency forecast's history.
