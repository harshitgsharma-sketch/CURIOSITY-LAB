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
