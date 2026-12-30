"""Group D: reader-submitted claims (shared/asked.py), the workshop's fixed claim set, Hindi strings."""
import json
import re
from pathlib import Path

import pytest

from shared import asked

ROOT = Path(__file__).resolve().parent.parent
CLAIMS = [{"id": "lk-rain", "claim": "A weak monsoon leaves Udaipur's lakes low", "verdict": "not supported", "href": "dashboard.html?id=lakes"}]


def test_months_groups_reported_entries_newest_first():
    entries = [
        {"ref": "#1", "claim": "Lakes fill every good monsoon", "status": "tested", "month": "2027-01", "claim_ids": ["lk-rain", "nope"]},
        {"ref": "#2", "claim": "Still waiting", "status": "new"},
        {"ref": "#3", "claim": "Can't do this one", "status": "untestable", "month": "2027-02", "note": "No public data."},
    ]
    out = asked.months(entries, CLAIMS)
    assert [m["month"] for m in out] == ["2027-02", "2027-01"]
    assert out[1]["items"][0]["answers"] == [CLAIMS[0]]          # unknown claim ids are dropped


@pytest.mark.parametrize("text", ["mail me at someone@example.com", "call +91 98765 43210"])
def test_personal_details_are_refused(text):
    with pytest.raises(ValueError):
        asked.months([{"ref": "#9", "claim": text, "status": "tested", "month": "2027-01"}], CLAIMS)


def test_triage_file_is_valid_and_has_no_personal_details():
    data = json.loads((ROOT / "reader" / "triage.json").read_text())
    asked.months(data["entries"], [])


def _js_list(path, name):
    return re.findall(r'"([a-z0-9-]+)"', (ROOT / path).read_text().split(name, 1)[1])


def test_workshop_set_claims_exist_and_are_guessable():
    ids = _js_list("site/workshop/set.js", "WORKSHOP_SET")
    assert len(ids) == 10 and len(set(ids)) == 10
    hub = (ROOT / "site" / "data" / "hub.js").read_text()
    h = json.loads(hub[hub.index("{"):hub.rstrip().rstrip(";").rindex("}") + 1])
    by = {c["id"]: c for c in h["claims"]}
    for i in ids:
        assert i in by, i
        assert by[i]["verdict"] in ("supported", "mixed", "not supported"), i


def test_hindi_strings_have_no_duplicate_ids():
    ids = re.findall(r'^\s+"([a-z0-9-]+)":', (ROOT / "site" / "assets" / "hi.js").read_text(), re.M)
    assert len(ids) == len(set(ids))
