"""Registry of dashboards. Each built one is a package projects/<id>/ whose build() returns its page spec
and which may define HISTORY (findings that changed) in projects/<id>/history.py.

CROSS pages work across dashboards and are built after them. A cross page's build(ctx) may take a context
{"claims": every claim built so far} and may return "annotations": {claim_id: {...}} merged into those claims
(e.g. robustness and time-machine results)."""

BUILT = ["cricket", "hype", "body", "earth", "orbit", "pop", "words", "breathe", "monsoon", "incumbency", "heat", "lakes"]

CROSS = ["connections", "atlas", "robustness", "forecasts", "myths"]

PLANNED = [
]
