// Plain-language definitions. The renderer underlines the first use of each term on a page.
// topic: optional dashboard name for terms that only matter there.
window.GLOSSARY = [
  // ---- how we test (every dashboard)
  { term: "Base rate", aliases: ["base rates", "by chance", "chance level"], def: "How often the outcome happens anyway. 'The toss winner won 52%' only matters next to the 50% a coin flip would give." },
  { term: "p-value", aliases: ["p ="], def: "The chance of seeing a result at least this strong if there were really nothing there. Below 0.05 is the usual bar for 'probably real'." },
  { term: "Holm correction", aliases: ["Holm", "adjusted p", "multiple testing", "survives correction", "multiple tests"], def: "An adjustment for running several tests on one page. With ten tests, one will often pass by luck; Holm raises the bar so the page as a whole stays honest." },
  { term: "Effect size", aliases: ["effect sizes"], def: "How big a difference is, not just whether it exists. A huge sample can make a tiny, unimportant edge 'significant'." },
  { term: "Permutation test", aliases: ["permutation", "shuffled", "shuffle"], def: "Shuffle the labels (e.g. the order of a batter's innings) thousands of times and see how often the shuffled data beats the real result. That share is the p-value." },
  { term: "Fair null", aliases: ["null model", "null"], def: "The 'nothing is going on' world we compare against. It must keep everything except the claimed effect; otherwise a quirk of the data or the method can pass for a finding." },
  { term: "Look-ahead bias", aliases: ["look-ahead", "hindsight"], def: "Accidentally using information that wasn't available at the time, such as rating a team on matches it hadn't yet played." },
  { term: "Overlapping samples", aliases: ["non-overlapping"], def: "When data points share most of their information they aren't independent, and tests overstate how sure we can be." },
  { term: "Bootstrap interval", aliases: ["95% interval", "95% range", "bootstrap"], def: "A range for a number found by re-sampling the data thousands of times. If a correlation's interval includes zero, the link may not exist." },
  { term: "Wilson interval", aliases: [], def: "A 95% range for a percentage that behaves well even with small samples." },
  { term: "Seeded randomness", aliases: ["seeded"], def: "Every simulation starts from a fixed random seed, so rebuilding the site gives exactly the same numbers." },
  { term: "Placebo test", aliases: ["placebo", "placebo check"], def: "Running the exact same test where no effect should exist (another month, another date). If the placebo 'finds' something too, the method is fooling us." },
  { term: "Sign test", aliases: [], def: "Count how many cases went one way (e.g. higher in January) and ask how unlikely that count is if each case were a coin flip." },
  // ---- hype
  { term: "Pageviews", aliases: ["views"], topic: "Hype Meter", def: "Times a Wikipedia article was opened by a human reader (Wikimedia filters out known bots and crawlers)." },
  { term: "Rayleigh test", aliases: ["Rayleigh"], def: "Tests whether dates or times (on a clock or calendar that wraps round) bunch together, or are spread evenly as chance would give." },
  // ---- earth
  { term: "Aftershock", aliases: ["aftershocks"], topic: "Restless Earth", def: "A smaller quake triggered by a bigger one nearby, days to years later. Removed before testing timing claims, because they bunch by nature." },
  { term: "Magnitude", aliases: ["M6+", "M7+", "M5+"], topic: "Restless Earth", def: "Earthquake size on a log scale: each step up is about 32 times more energy. M6+ quakes are recorded worldwide; smaller ones depend on local seismometers." },
  { term: "Poisson", aliases: ["random arrivals"], def: "The pattern of events that happen independently at a steady average rate. Its counts vary by about as much as their average." },
  // ---- orbit
  { term: "Lunar distance", aliases: ["LD"], topic: "Orbit Traffic", def: "The distance from Earth to the Moon, about 384,000 km. Asteroid passes are often measured in these." },
  { term: "Circular-shift null", aliases: ["circular shift", "shifted sunspot series"], def: "A fair test for two slowly waving series: slide one along in time by random amounts. Its rhythm stays, any real alignment breaks." },
  { term: "AUROC", aliases: [], def: "How well a number separates two outcomes (e.g. re-elected or not). 0.5 is a coin flip, 1.0 is perfect; 0.7+ is usually called useful." },
  // ---- incumbency
  { term: "Incumbent", aliases: ["sitting MP", "sitting MPs", "incumbents"], topic: "Anti-Incumbency", def: "The current holder of a seat, standing again." },
  { term: "Turncoat", aliases: ["party-switchers", "switch parties"], topic: "Anti-Incumbency", def: "A candidate standing for a different party from last time." },
  // ---- cricket
  { term: "Luck share", aliases: ["luck shares"], topic: "Cricket", def: "How much of the spread in team win records chance alone would produce. If every match were a coin flip, some teams would still finish 9–5 and others 5–9; the luck share is that coin-flip spread divided by the real spread." },
  { term: "True-talent spread", aliases: ["true talent", "skill spread"], topic: "Cricket", def: "The part of the spread in win records left after removing what coin flips produce: real differences in team strength." },
  { term: "Elo rating", aliases: ["Elo", "Elo ratings"], topic: "Cricket", def: "A running strength score: winners take points from losers, more for upsets. We only use ratings from before each match, so there's no look-ahead." },
  { term: "Close finish", aliases: ["close finishes", "close games", "close matches"], topic: "Cricket", def: "Limited-overs games won by a small margin: T20 by 10 runs or fewer or with 6 balls or fewer to spare (ODI: 20 runs / 12 balls)." },
  { term: "Hot hand", aliases: [], topic: "Cricket", def: "The idea that a player on a good run is more likely to succeed next time than their usual form suggests." },
  { term: "Nervous nineties", aliases: ["nineties"], topic: "Cricket", def: "The belief that batters get out between 90 and 99 more often than normal because they tense up near a century." },
  { term: "Hazard", aliases: ["dismissal rate"], topic: "Cricket", def: "The chance of getting out at a given score, among batters who reached that score." },
  { term: "Neutral venue", aliases: ["neutral venues", "neutral"], topic: "Cricket", def: "A ground in a country (or for the IPL, a city) that is home to neither team." },
  { term: "Impact Player rule", aliases: ["Impact Player"], topic: "Cricket", def: "IPL rule from 2023 that lets each team swap in a substitute during the match, effectively adding a batter or bowler." },
  { term: "Duckworth–Lewis–Stern", aliases: ["DLS", "D/L"], topic: "Cricket", def: "The method that resets targets in rain-shortened limited-overs games. We leave these games out of chasing tests because the target was changed." },
  // ---- across dashboards and the heat page
  { term: "Specification curve", aliases: ["specification curves", "multiverse", "re-ran this test", "versions agree"], def: "The same claim tested many ways, each with a different reasonable choice (time window, threshold, what counts as a case). If most versions agree, the verdict doesn't hinge on one choice." },
  { term: "Robust", aliases: ["Somewhat robust", "Fragile"], def: "How many reasonable versions of a test agree with the published verdict: Robust = 80% or more, Fragile = under 50%." },
  { term: "Pre-registration", aliases: ["pre-registered", "written down before"], def: "Writing the prediction and the test down before seeing the data, so the result can't quietly shape the question. Ours are in research/PREREGISTRATION.md." },
  { term: "Negative control", aliases: ["negative controls", "positive control"], def: "A case where the answer is already known, used to check the test itself. A streak test should find nothing in streak-free data (negative) and find the streaks in data known to cluster (positive)." },
  { term: "Hindcast", aliases: ["backtest", "backtested", "backtests"], def: "Running a forecasting method as if it were made in each past year, using only the data available then, to see how it would have done." },
  { term: "Coverage", aliases: ["80% range", "80% ranges"], def: "How often a forecast range contains what actually happened. An honest 80% range should catch the outcome about 8 times in 10." },
  { term: "Interval score", aliases: [], def: "A forecast score: the width of the range plus a penalty for misses that grows with how far they missed. Lower is better; it rewards ranges that are both narrow and right." },
  { term: "Brier score", aliases: [], def: "A score for probability guesses: the squared gap between how sure you were and what happened. 0 is perfect; guessing evenly between three answers scores 0.67." },
  { term: "Declustering", aliases: ["declustered", "aftershocks removed"], def: "Removing aftershocks (quakes close in time and place to a bigger one) so each remaining quake is an independent event." },
  { term: "Sign-flip test", aliases: ["sign flip", "sign flips"], def: "With a few yearly differences, flip the sign of each at random in every possible way; if the real average is larger than nearly all flipped ones, the difference is unlikely to be chance." },
  { term: "ERA5", aliases: ["reanalysis"], topic: "Heat", def: "A reconstruction of past weather from every available observation, combined by a weather model (ECMWF). It fills gaps between stations; we check it against the Udaipur airport station." },
  { term: "Wet-bulb temperature", aliases: ["wet-bulb", "humid heat"], topic: "Heat", def: "The temperature a wet cloth would cool to: it combines heat and humidity. Above about 31 °C the body struggles to cool itself by sweating." },
  { term: "Day–night range", aliases: ["day–night gap", "diurnal range"], topic: "Heat", def: "The gap between the day's highest and lowest temperature. It shrinks when nights warm faster than days." },
  { term: "Attention", aliases: ["talked about"], topic: "Myth Matrix", def: "How much a belief is discussed: one fixed phrase's frequency in Google Books and the matching Wikipedia article's daily readers. It measures talk, not belief." },
];
