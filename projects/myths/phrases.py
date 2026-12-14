"""Attention measures for each claim, fixed on 2026-12-14 BEFORE any attention number was downloaded
(research/PREREGISTRATION.md, idea 1). Do not edit to change a result; add a Deviations entry instead.

claim id -> (Google Books phrase, English Wikipedia article). None = no sensible measure; the claim is left out and listed.
One article may cover several claims; that is a stated limitation.
Wikipedia titles are resolved through redirects (MediaWiki API) before views are counted, because views of a redirect
page count only people who typed that exact title. Books: mean yearly frequency 2000–2022, case-insensitive.
Web: mean daily views of the resolved article, 1 January 2016 to the latest full day.
"""

PHRASES = {
    # cricket
    "cr-toss": ("won the toss", "Toss (cricket)"),
    "cr-home": ("home advantage", "Home advantage"),
    "cr-luck-tests": None, "cr-luck-odis": None, "cr-luck-t20is": None, "cr-luck-ipl": None,
    "cr-hot": ("hot hand", "Hot hand"),
    "cr-chase-ipl": ("chasing team", None),
    "cr-chase-t20i": None, "cr-chase-trend": None,
    "cr-dew": ("dew factor", None),
    "cr-nineties": ("nervous nineties", "Nervous nineties"),
    "cr-clutch": ("clutch player", "Clutch (sports)"),
    "cr-cluster-tests": ("wickets in quick succession", None),
    "cr-cluster-limited": None,
    "cr-impact": ("impact player", None),
    "cr-rr-home": None, "cr-jaipur-chase": None,
    # attention
    "hy-weekend": None,
    "hy-january": ("new year's resolution", "New Year's resolution"),
    "hy-deaths": None, "hy-fade": None,
    "hy-anniv": None, "hy-buzz": ("hype cycle", "Gartner hype cycle"),
    "hy-udaipur": None,
    # births and flu
    "bc-weekend": None, "bc-holidays": None,
    "bc-f13": ("Friday the 13th", "Friday the 13th"),
    "bc-halloween": None, "bc-valentine": None,
    "bc-september": None,
    "bc-flu-winter": ("flu season", "Flu season"),
    "bc-flu-india": None,
    "bc-covid": None,
    # earth
    "ea-trend": ("earthquakes are increasing", None),
    "ea-cluster": ("earthquake swarm", "Earthquake swarm"),
    "ea-moon": ("full moon", "Full moon"),
    "ea-night": None,
    "ea-month": ("earthquake weather", "Earthquake weather"),
    "ea-udaipur": None,
    # orbit
    "or-growth": ("satellite launches", None),
    "or-junk": ("space junk", "Space debris"),
    "or-starlink": ("Starlink", "Starlink"),
    "or-sun": ("solar maximum", "Solar maximum"),
    "or-neo": ("near-Earth asteroid", "Near-Earth object"),
    "or-isro": ("ISRO", "Indian Space Research Organisation"),
    # pop
    "po-shorter": ("songs are getting shorter", None),
    "po-stickier": None,
    "po-sadder": ("sad songs", None),
    "po-louder": ("loudness war", "Loudness war"),
    "po-minor": ("minor key", "Minor scale"),
    # words
    "wo-emotion": None,
    "wo-self": ("rising individualism", "Individualism"),
    "wo-swear": ("swear words", "Profanity"),
    "wo-ok": None, "wo-war": None, "wo-cycles": None, "wo-rajasthan": None,
    # air
    "br-diwali": ("Diwali pollution", "Air pollution in Delhi"),
    "br-november": None,
    "br-trend": None, "br-weekend": None, "br-night": None,
    "br-lockdown": None, "br-ud-clean": None, "br-ud-diwali": None,
    # monsoon and prices
    "mo-food": ("food inflation", "Food inflation"),
    "mo-onion": ("onion prices", None),
    "mo-pulse": None,
    "mo-enso": ("El Nino", "El Niño–Southern Oscillation"),
    "mo-onion-season": None, "mo-tomato-season": None,
    "mo-ud-trend": None, "mo-ud-enso": None, "mo-rj-food": None,
    # elections
    "in-lose": ("anti-incumbency", "Anti-incumbency"),
    "in-disadvantage": ("incumbency advantage", "Incumbent"),
    "in-era": None,
    "in-turncoat": ("defection", "Anti-defection law"),
    "in-women": None, "in-margin": None, "in-rajasthan": None, "in-assembly": None,
    # heat
    "ht-summer": ("heat wave", "Heat wave"),
    "ht-nights": ("urban heat island", "Urban heat island"),
    "ht-early": None, "ht-hotdays": None,
    "ht-winter": None, "ht-erratic": None,
    "ht-heavy": ("cloudburst", "Cloudburst"),
    "ht-humid": ("wet-bulb temperature", "Wet-bulb temperature"),
    "ht-lakes": None,
}

# H1.2 groups, fixed with the phrases.
FOLK = {"cr-toss", "cr-home", "cr-hot", "cr-chase-ipl", "cr-dew", "cr-nineties", "cr-clutch", "cr-cluster-tests", "cr-impact",
        "bc-f13", "ea-moon", "ea-month", "hy-january"}
SCIENCE = {"or-growth", "or-junk", "or-starlink", "or-sun", "or-neo", "or-isro", "wo-self", "wo-swear", "ea-trend", "ea-cluster",
           "po-louder", "po-minor"}
