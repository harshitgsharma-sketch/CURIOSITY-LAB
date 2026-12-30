"""Fetch data, run every dashboard's analysis and write the site's data files.

Usage:
  .venv/bin/python run.py                     # every built dashboard (cached data where fresh)
  .venv/bin/python run.py --refresh           # force fresh downloads
  .venv/bin/python run.py --only cricket      # just some dashboards (the hub keeps the others' last results)
"""
import importlib
import inspect
import json
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from projects import BUILT, CROSS, PLANNED
from shared import page, sources

CARD_KEYS = ("id", "num", "title", "question", "status", "headline", "takeaway", "evidence", "kind")
AUTO_HISTORY = page.OUT_DIR.parent.parent / "history" / "auto_changes.json"


def _auto_history(prev_claims, claims, generated):
    """Compare this build's verdicts with the previous build's and log every change (append-only file, committed),
    so the 'What changed' page records shifts that come from new data, not only from code reviews."""
    log = json.loads(AUTO_HISTORY.read_text()) if AUTO_HISTORY.exists() else []
    before = {c["id"]: c for c in prev_claims}
    date = generated[:10]
    why = ("Automatic: new data arrived and the same test, re-run unchanged, gave a different verdict." if not _code_changed() else
           "Automatic: logged in a build that also changed the analysis code, so the change may come from the method rather than new data. "
           "See this date's commit for what changed.")
    for c in claims:
        b = before.get(c["id"])
        if b and b.get("verdict") != c.get("verdict") and not any(h["claim_id"] == c["id"] and h["date"] == date for h in log):
            log.append({"date": date, "claim_id": c["id"], "project": c["project"], "verdict": c["verdict"],
                        "change": f"{c['claim']}: from '{page.VERDICT_WORD.get(b['verdict'], b['verdict'])}' to '{page.VERDICT_WORD.get(c['verdict'], c['verdict'])}'",
                        "before": b.get("takeaway", ""), "after": c.get("takeaway", ""), "anchor": page.slug(c["panel"]) if c.get("panel") else "",
                        "why": why, "auto": True})
    AUTO_HISTORY.parent.mkdir(exist_ok=True)
    AUTO_HISTORY.write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n")
    return log


def _code_changed():
    """True when the analysis code differs from the last commit (then a verdict change may be a method change, not new data)."""
    import subprocess
    try:
        out = subprocess.run(["git", "status", "--porcelain", "--", "projects", "shared"], cwd=Path(__file__).parent,
                             capture_output=True, text=True, timeout=20).stdout
        return bool(out.strip())
    except Exception:
        return True


def _previous():
    data = page.read_hub()
    prev = {p["id"]: {"card": p} for p in data.get("projects", [])}
    for k in ("claims", "now"):
        for item in data.get(k, []):
            prev.setdefault(item["project"], {}).setdefault(k, []).append(item)
    return prev


def _history(pid):
    try:
        return list(importlib.import_module(f"projects.{pid}.history").HISTORY)
    except ModuleNotFoundError:
        return []


def _stamp_pages(generated):
    """Point every page at this build's data (data/hub.js?v=STAMP) so browsers don't show yesterday's numbers."""
    import re
    stamp = re.sub(r"\D", "", generated)[:12]
    for f in (page.OUT_DIR.parent).glob("*.html"):
        t = f.read_text()
        t2 = re.sub(r'data/hub\.js(\?v=\w+)?"', f'data/hub.js?v={stamp}"', t)
        if t2 != t:
            f.write_text(t2)


def main(argv):
    sources.REFRESH = "--refresh" in argv
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    unknown = (only or set()) - set(BUILT) - set(CROSS)
    if unknown:
        sys.exit(f"Unknown dashboard(s): {', '.join(sorted(unknown))}. Built: {', '.join(BUILT)}")
    previous = _previous()
    prev_hub = page.read_hub()
    annotations = dict(prev_hub.get("annotations", {}))
    rebuilt_cross = set()

    cards, claims, now, history = [], [], [], []
    for num, pid in enumerate(BUILT + CROSS, start=1):
        href = f"dashboard.html?id={pid}"
        history += [dict(h, project=pid) for h in _history(pid)]
        if only and pid not in only:
            prev = previous.get(pid, {})
            if "card" in prev:
                cards.append(prev["card"])
            claims += prev.get("claims", [])
            now += prev.get("now", [])
            continue
        t0 = time.time()
        sources.LOG.clear()
        try:
            mod = importlib.import_module(f"projects.{pid}")
            spec = mod.build({"claims": claims}) if inspect.signature(mod.build).parameters else mod.build()
            spec.update(id=pid, num=num)
            spec.setdefault("kind", "cross" if pid in CROSS else "dashboard")
            if "annotations" in spec:
                rebuilt_cross.add(pid)
                annotations = {k: v for k, v in annotations.items() if v.get("_from") != pid}
                for cid, ann in spec.pop("annotations").items():
                    annotations.setdefault(cid, {"_from": pid}).update(ann)
            spec["datasets"] = [{"name": k, "end": v} for k, v in sorted(sources.LOG.items(), key=lambda kv: kv[1])]
            page.write_project(spec)
            card = {k: spec.get(k) for k in CARD_KEYS}
            card.update(href=href, datasets=spec["datasets"], n_claims=len(spec.get("claims", [])),
                        local_line=(spec.get("story") or {}).get("local_line"))
            for c in spec.get("claims", []):
                c.update(project=pid, project_title=spec["title"],
                         href=href + ("#" + page.slug(c["panel"]) if c.get("panel") else ""))
                claims.append(c)
            for n in spec.get("now", []):
                n.update(project=pid, project_title=spec["title"], href=href)
                now.append(n)
            print(f"[{pid}] {card['status']:<14} {time.time() - t0:5.1f}s  {len(spec.get('claims', []))} claims  {card['title']}")
        except Exception as e:
            traceback.print_exc()
            prev = previous.get(pid, {})
            card = dict(prev.get("card") or {"id": pid, "num": num, "title": pid, "question": "", "href": href},
                        status="error", headline=f"Last run failed: {type(e).__name__}: {e}")
            claims += prev.get("claims", [])
            now += prev.get("now", [])
            print(f"[{pid}] ERROR {e}")
        cards.append(card)

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    for c in claims:
        for k in ("robust", "timeline"):
            c.pop(k, None)
        ann = annotations.get(c["id"])
        if ann:
            c.update({k: v for k, v in ann.items() if not k.startswith("_")})
    history += _auto_history(prev_hub.get("claims", []), claims, generated)
    page.write_hub(sorted(cards, key=lambda c: c["num"]), generated, claims, now,
                   sorted(history, key=lambda h: h["date"], reverse=True), PLANNED, annotations)
    from shared import asked
    asked.write(claims, page.OUT_DIR)
    _stamp_pages(generated)
    print(f"{len(claims)} claims, {len(now)} current readings -> site/data/hub.js")
    print("serve: python3 -m http.server 8778 --directory site  ->  http://localhost:8778")


if __name__ == "__main__":
    main(sys.argv[1:])
