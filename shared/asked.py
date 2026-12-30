"""'You asked, we tested': join reader/triage.json with this build's claims and write site/data/asked.js."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRIAGE = ROOT / "reader" / "triage.json"
REPORTED = ("tested", "untestable", "duplicate")
PERSONAL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?\d[\d \-]{8,}\d")   # emails and phone numbers never get published


def load(path=TRIAGE):
    if not path.exists():
        return []
    return json.loads(path.read_text()).get("entries", [])


def months(entries, claims):
    """[{month, items: [{ref, claim, place, status, note, answers: [{id, claim, verdict, href}]}]}], newest month first."""
    by = {c["id"]: c for c in claims}
    out = {}
    for e in entries:
        if e.get("status") not in REPORTED or not re.fullmatch(r"\d{4}-\d{2}", str(e.get("month", ""))):
            continue
        text = str(e.get("claim", ""))
        if PERSONAL.search(text) or PERSONAL.search(str(e.get("note", ""))):
            raise ValueError(f"reader/triage.json entry {e.get('ref')}: looks like it contains an email or phone number")
        answers = [{k: by[i][k] for k in ("id", "claim", "verdict", "href")} for i in e.get("claim_ids", []) if i in by]
        out.setdefault(e["month"], []).append({"ref": e.get("ref"), "claim": text, "place": e.get("place"), "status": e["status"],
                                               "note": e.get("note", ""), "answers": answers})
    return [{"month": m, "items": out[m]} for m in sorted(out, reverse=True)]


def write(claims, out_dir):
    entries = load()
    data = {"months": months(entries, claims), "open": sum(e.get("status") in ("new", "testable") for e in entries)}
    (out_dir / "asked.js").write_text("window.ASKED = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    return data
