"""Build page specs (panels of Plotly traces, tables, tiles, notes) and write them for the site.

Colors are CSS token names ("--accent", "--c3"...), optionally with alpha ("--accent@0.2");
the browser resolves them so charts follow light/dark mode. Green/amber/red ("--good", "--warn",
"--bad") are reserved for verdicts; use --accent/--accent-2/--c3.. for ordinary series.

A project's build() returns:
  {id, num, title, question, status, headline, takeaway, evidence, sources,
   segments: [..] (optional, e.g. ["Tests", "ODIs"]), panels, claims, now}
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

OUT_DIR = Path(__file__).resolve().parent.parent / "site" / "data"
SERIES_COLORS = ["--accent", "--accent-2", "--c3", "--c4", "--c5", "--c6"]
VERDICT_WORD = {"supported": "Holds up", "mixed": "Partly holds", "not supported": "Doesn't hold",
                "descriptive": "Can't be tested"}


# ------------------------------------------------------------- data helpers

def xs(index):
    out = []
    for d in index:
        if isinstance(d, (pd.Timestamp, np.datetime64)):
            out.append(pd.Timestamp(d).strftime("%Y-%m-%d"))
        else:
            out.append(d.item() if hasattr(d, "item") else d)
    return out


def ys(values, nd=4):
    return [None if v is None or not np.isfinite(v) else round(float(v), nd) for v in np.asarray(values, dtype=float)]


# ------------------------------------------------------------------ traces

def line(x, y, name, color="--accent", width=1.8, dash=None, axis=None, fill=None, fillcolor=None, hover=None,
         legend=True, mode="lines", marker=None):
    t = {"type": "scatter", "mode": mode, "x": x, "y": y, "name": name,
         "line": {"color": color, "width": width}, "showlegend": legend}
    if dash:
        t["line"]["dash"] = dash
    if axis:
        t["yaxis"] = axis
    if fill:
        t["fill"] = fill
        t["fillcolor"] = fillcolor or color + "@0.15"
    if hover:
        t["hovertemplate"] = hover
    if marker:
        t["marker"] = marker
    return t


def series_line(s: pd.Series, name, color="--accent", **kw):
    return line(xs(s.index), ys(s.values), name, color, **kw)


def band(x, lo, hi, name, color="--accent@0.15"):
    """Shaded interval between lo and hi (two traces)."""
    return [line(x, hi, name + " upper", "--line", width=0, legend=False, hover="skip"),
            {**line(x, lo, name, "--line", width=0, fill="tonexty", fillcolor=color, hover="skip"), "hoverinfo": "skip"}]


def points(x, y, name, color="--accent", size=8, symbol="circle", text=None, axis=None, hover=None, err=None):
    t = {"type": "scatter", "mode": "markers" + ("+text" if text else ""), "x": x, "y": y, "name": name,
         "marker": {"color": color, "size": size, "symbol": symbol, "line": {"color": "--card", "width": 1.2}}}
    if text:
        t["text"], t["textposition"], t["textfont"] = text, "top center", {"color": "--ink", "size": 11}
    if axis:
        t["yaxis"] = axis
    if hover:
        t["hovertemplate"] = hover
    if err is not None:
        t["error_y"] = {"type": "data", "symmetric": False, "array": err[1], "arrayminus": err[0],
                        "color": "--muted", "thickness": 1, "width": 3}
    return t


def bars(x, y, name, color="--accent", text=None, horizontal=False, err=None, hover=None):
    t = {"type": "bar", "x": y if horizontal else x, "y": x if horizontal else y, "name": name,
         "marker": {"color": color}, "orientation": "h" if horizontal else "v"}
    if text:
        t["text"], t["textposition"], t["cliponaxis"] = text, "outside", False
    if err is not None:
        key = "error_" + ("x" if horizontal else "y")
        if isinstance(err, tuple):
            t[key] = {"type": "data", "symmetric": False, "array": err[1], "arrayminus": err[0], "color": "--muted", "thickness": 1}
        else:
            t[key] = {"type": "data", "array": err, "color": "--muted", "thickness": 1}
    if hover:
        t["hovertemplate"] = hover
    return t


# ------------------------------------------------------------------ shapes

def vline(x, color="--muted", dash="dot"):
    return {"type": "line", "xref": "x", "yref": "paper", "x0": x, "x1": x, "y0": 0, "y1": 1,
            "line": {"color": color, "width": 1, "dash": dash}}


def hline(y, color="--muted", dash="dot", axis="y"):
    return {"type": "line", "xref": "paper", "yref": axis, "x0": 0, "x1": 1, "y0": y, "y1": y,
            "line": {"color": color, "width": 1, "dash": dash}}


def vrect(x0, x1, color="--muted@0.15"):
    return {"type": "rect", "xref": "x", "yref": "paper", "x0": x0, "x1": x1, "y0": 0, "y1": 1,
            "fillcolor": color, "line": {"width": 0}, "layer": "below"}


def label(x, y, text, color="--muted", xanchor="left", yanchor="bottom", yref="y"):
    return {"x": x, "y": y, "xref": "x", "yref": yref, "text": text, "showarrow": False,
            "xanchor": xanchor, "yanchor": yanchor, "font": {"size": 11, "color": color}}


# ------------------------------------------------------------------ panels

def chart(title, help, traces, layout=None, shapes=None, wide=False, height=320, annotations=None):
    lay = dict(layout or {})
    if shapes:
        lay["shapes"] = shapes
    if annotations:
        lay["annotations"] = annotations
    return {"kind": "chart", "title": title, "help": help, "traces": traces, "layout": lay, "wide": wide, "height": height}


def table(title, help, columns, rows, wide=False):
    return {"kind": "table", "title": title, "help": help, "columns": columns, "rows": rows, "wide": wide}


def tiles(title, help, items, wide=False):
    """items: [{"value": "42%", "label": "...", "tone": "good"|"bad"|None}] (tone = verdict colour only)"""
    return {"kind": "tiles", "title": title, "help": help, "items": items, "wide": wide}


def note(title, html, wide=False):
    return {"kind": "note", "title": title, "html": html, "wide": wide}


def pill(text, tone):
    return {"pill": text, "tone": tone}


def vpill(verdict):
    """Table cell showing a verdict in the site's verdict colours."""
    return {"pill": VERDICT_WORD.get(verdict, verdict), "tone": verdict.replace(" ", "-")}


# ----------------------------------------------------- roles, claims, now

def role(panel, r, segment=None):
    """Tag a panel's place on the page: 'now', 'key' (the evidence that settles it), 'support', 'method'.
    segment: optional label (e.g. 'IPL') used by the page's segment switch."""
    panel["role"] = r
    if segment:
        panel["segment"] = segment
    return panel


def local(p): return role(p, "local")      # "Close to home: Udaipur & Rajasthan" (never hidden by the segment switch)
def key(p, segment=None): return role(p, "key", segment)
def support(p, segment=None): return role(p, "support", segment)
def method(p, segment=None): return role(p, "method", segment)
def current(p, segment=None): return role(p, "now", segment)


def fmt_p(p):
    if p is None or not np.isfinite(p):
        return "p n/a"
    return "p < 0.001" if p < 0.001 else (f"p = {p:.3f}" if p < 0.01 else f"p = {p:.2f}")


def pct(x, nd=0):
    return "–" if x is None or not np.isfinite(x) else f"{100 * x:.{nd}f}%"


def verdict_from_p(p, adj=None, n=None, min_n=None):
    """supported: passes after multiple-testing correction; mixed: passes only before correction;
    not supported: doesn't pass; descriptive: too few cases to test."""
    if min_n is not None and n is not None and n < min_n:
        return "descriptive"
    if p is None or not np.isfinite(p):
        return "descriptive"
    a = adj if adj is not None else p
    return "supported" if a < 0.05 else ("mixed" if p < 0.05 else "not supported")


def survives(p, adj):
    """Plain words for multiple-testing status."""
    if not np.isfinite(p):
        return ""
    if p >= 0.05:
        return "not significant"
    return "survives correction for multiple tests" if adj < 0.05 else "does not survive correction for multiple tests"


def claim(cid, claim_text, takeaway, evidence, verdict, panel=None, segment=None, metric=None, tags=(), null=None):
    """One tested (or untestable) claim.

    panel:  title of the chart that settles it (the claims index links straight to it).
    metric: {"kind": "p", "value", "adj"} | {"kind": "share", "value", "lo", "hi"} |
            {"kind": "corr", "value", "lo", "hi"} | {"kind": "auroc", "value"} — drives the evidence meter.
    null:   optional chance world for the 'shuffle the universe' replay, from null_world() or coin_world().
    """
    c = {"id": cid, "claim": claim_text, "takeaway": takeaway, "evidence": evidence, "verdict": verdict,
         "panel": panel, "segment": segment, "metric": metric, "tags": list(tags)}
    if null:
        c["null"] = null
    return c


def null_world(null, obs, side, label, unit=""):
    """A permutation/simulation null for the browser replay: 200 quantiles, the observed value, which tail
    counts as 'at least as extreme' ('greater' | 'less' | 'two'), and plain words for the statistic."""
    from .stats import null_quantiles
    return {"kind": "sample", "q": null_quantiles(null), "obs": float(obs), "side": side, "label": label, "unit": unit}


def coin_world(k, n, p0, side, label):
    """A binomial null the browser simulates live: n trials at base rate p0; the observed count is k."""
    return {"kind": "binomial", "k": int(k), "n": int(n), "p0": float(p0), "side": side, "label": label}


def now_item(label, value, note, trust, segment=None, tone=None, place=None):
    """A current reading. trust: 'high' | 'medium' | 'low' (how far the evidence backs reading much into it).
    place: 'udaipur' | 'rajasthan' | 'india' for readings shown first to a reader in Udaipur."""
    return {"label": label, "value": value, "note": note, "trust": trust, "segment": segment, "tone": tone, "place": place}


def story(hook, local_html, local_line):
    """The page's opening: the question people ask (hook), and what the finding means for someone in Udaipur.
    local_html: a short paragraph or list (generated from the numbers); local_line: one sentence for the hub card."""
    return {"hook": hook, "local": local_html, "local_line": local_line}


def slug(text):
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")[:60]


# ------------------------------------------------------------------- write

def _clean(o):
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not math.isfinite(float(o)) else round(float(o), 8)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    return o


def write_project(spec: dict):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{spec['id']}.js").write_text("window.PROJECT = " + json.dumps(_clean(spec), separators=(",", ":")) + ";\n")


def write_hub(cards, generated, claims=(), now=(), history=(), planned=(), annotations=None):
    """Site-wide index loaded on every page: dashboard cards, every claim, current readings,
    the findings history and the planned dashboards."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = {"generated": generated, "projects": list(cards), "claims": list(claims), "now": list(now),
            "history": list(history), "planned": list(planned), "annotations": annotations or {}}
    (OUT_DIR / "hub.js").write_text("window.HUB = " + json.dumps(_clean(data), separators=(",", ":")) + ";\n")


def read_hub():
    f = OUT_DIR / "hub.js"
    if not f.exists():
        return {}
    try:
        return json.loads(f.read_text()[len("window.HUB = "):-2])
    except Exception:
        return {}


# ------------------------------------------------------------------- verdict helpers

LEAD = {"supported": "Yes", "mixed": "Probably, but not proven", "not supported": "No", "descriptive": "Can't tell"}


def verdict(p, adj, effect_ok=True):
    """Holds up = passes after Holm correction AND the effect is big enough to matter;
    Partly holds = passes only before correction, or real but too small; Doesn't hold otherwise."""
    if p is None or not np.isfinite(p):
        return "descriptive"
    if adj < 0.05:
        return "supported" if effect_ok else "mixed"
    return "mixed" if p < 0.05 else "not supported"


def holm_family(pvals: dict):
    """{name: p} -> {name: Holm-adjusted p}, for the primary tests on one page."""
    from .stats import holm
    keys = list(pvals)
    return dict(zip(keys, holm([pvals[k] for k in keys])))


def tests_table(names, fam, adj, verdicts):
    """Method panel listing every test on the page with raw and corrected p-values."""
    return method(table(
        "Every test on this page, corrected for multiple testing",
        f"{len(fam)} tests on one page: by chance alone some could pass at p < 0.05. The Holm correction raises the bar so the page as a whole stays honest.",
        ["Test", "p-value", "Holm-adjusted", "Verdict"],
        [[names[k], fmt_p(fam[k]), fmt_p(adj[k]).replace("p ", ""), vpill(verdicts.get(k, "descriptive"))] for k in fam]))


def summary_html(claims):
    return "<ul>" + "".join(f"<li><b>{c['claim']}</b> — {VERDICT_WORD.get(c['verdict'], c['verdict'])}. {c['takeaway']} "
                            f"<span class='sub'>{c['evidence']}</span></li>" for c in claims) + "</ul>"


def status_of(claims):
    v = [c["verdict"] for c in claims]
    return "supported" if "supported" in v else ("mixed" if "mixed" in v else ("not supported" if "not supported" in v else "descriptive"))
