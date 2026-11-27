"""Registry of dashboards. Each built one is a package projects/<id>/ whose build() returns its page spec
and which may define HISTORY (findings that changed) in projects/<id>/history.py."""

BUILT = ["cricket"]

PLANNED = [
    {"id": "monsoon", "title": "Monsoon to Plate", "blurb": "Does a weak monsoon really push up food prices? IMD rainfall vs mandi prices."},
    {"id": "hype", "title": "Hype Meter", "blurb": "Do Wikipedia attention spikes fade on a predictable curve?"},
    {"id": "words", "title": "Word Weather", "blurb": "Which words rise and fall in books, and is any of it cyclical? (Google Books Ngram)"},
    {"id": "breathe", "title": "Breathe", "blurb": "Diwali, stubble burning and winter: what actually drives India's bad-air days? (OpenAQ/CPCB)"},
    {"id": "body", "title": "The Body's Calendar", "blurb": "Births by day of the year and flu seasons: which rhythms are real? (US births, WHO FluNet)"},
    {"id": "earth", "title": "Restless Earth", "blurb": "Do earthquakes, fires and disasters cluster in time beyond chance? (USGS, NASA FIRMS, GDACS)"},
    {"id": "orbit", "title": "Orbit Traffic", "blurb": "Launch cadence, crowded orbits and near-Earth asteroids. (CelesTrak, Launch Library 2, NASA NeoWs)"},
    {"id": "pop", "title": "Pop Song Evolution", "blurb": "Are hits getting shorter, and do sounds come back in waves? (Billboard Hot 100)"},
    {"id": "incumbency", "title": "Anti-Incumbency Index", "blurb": "Do Indian voters really throw out sitting MLAs? (TCPD Lok Dhaba)"},
]
