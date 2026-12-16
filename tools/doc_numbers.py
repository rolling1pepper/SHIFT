"""Keep the numbers in the public documents equal to the pipeline's results.

A number that comes from the pipeline is written after an invisible marker: `<!--n:tells.happened-->68%`. This script
computes every named number from the aggregates in `derived/web` and compares, or rewrites the documents.

Usage:  python tools/doc_numbers.py            # check; exit 1 on a difference or an unknown name
        python tools/doc_numbers.py --write    # put the current numbers in
        python tools/doc_numbers.py --plain FILE   # print FILE without the markers, to paste elsewhere
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = [ROOT / "README.md", ROOT / "docs" / "METHOD.md", ROOT / "AI_SHOWCASE.md", ROOT / "docs" / "DEVPOST.md"]  # the last one is local
MARK = re.compile(r"<!--n:(?P<key>[\w.]+)-->(?P<value>[\d,.]+%?)")
CLOUD9 = "3429"  # Cloud9 GC

FORMATS = {
    "int": lambda v: f"{round(v):,}",
    "pct": lambda v: f"{round(v * 100)}%",
    "pts": lambda v: str(abs(round(v * 100))),  # percentage points, without the sign: the text says more or less
    "sec": lambda v: f"{abs(v):.1f}",
    "pts1": lambda v: f"{abs(v * 100):.1f}",  # percentage points with one decimal, without the sign
}


def facts(web):
    """Every number the documents may quote, formatted as they quote it."""
    read = lambda name: json.loads((web / name).read_text(encoding="utf-8"))
    index, league = read("index.json"), read("league.json")
    teams = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((web / "teams").glob("*.json"))]
    tells, side, op = league["tells"], league["one_side"], league["operator"]
    first = next(e for e in op["effects"] if e["side"] == "def" and e["metric"] == "first_contact")
    out = {
        "data.matches": (index["coverage"]["matches"], "int"), "data.maps": (index["coverage"]["maps"], "int"),
        "data.rounds": (index["coverage"]["rounds"], "int"), "data.teams": (len(index["teams"]), "int"),
        "tells.tested": (tells["tested"], "int"), "tells.promised": (tells["promised"], "pct"),
        "tells.happened": (tells["happened"], "pct"), "tells.usual": (tells["usual"], "pct"),
        "usual.tested": (league["usual_tested"], "int"), "usual.promised": (league["usual_promised"], "pct"),
        "usual.happened": (league["usual_happened"], "pct"),
        "side.tested": (side["tested"], "int"), "side.promised": (side["promised"], "pct"),
        "side.happened": (side["happened"], "pct"), "side.others": (side["others"], "pct"),
        "side.there": (side["payoff"]["there"]["change"], "pts"), "side.elsewhere": (side["payoff"]["elsewhere"]["change"], "pts"),
        "side.there_low": (side["payoff"]["there"]["low"], "pts1"), "side.there_high": (side["payoff"]["there"]["high"], "pts1"),
        "side.elsewhere_low": (side["payoff"]["elsewhere"]["low"], "pts1"), "side.elsewhere_high": (side["payoff"]["elsewhere"]["high"], "pts1"),
        "head.tested": (side["headlines"]["tested"], "int"), "head.promised": (side["headlines"]["promised"], "pct"),
        "head.happened": (side["headlines"]["happened"], "pct"), "head.others": (side["headlines"]["others"], "pct"),
        "head.above": (side["headlines"]["above_others"], "int"),
        "side.cases": (sum(len(t["one_side"]) for t in teams), "int"),
        "side.teams": (sum(bool(t["one_side"]) for t in teams), "int"),
        "holders.tested": (op["holders"]["tested"], "int"), "holders.promised": (op["holders"]["promised"], "pct"),
        "holders.happened": (op["holders"]["happened"], "pct"),
        "buys.tested": (op["buys"]["tested"], "int"), "buys.promised": (op["buys"]["promised"], "pct"),
        "buys.happened": (op["buys"]["happened"], "pct"), "buys.others": (op["buys"]["prior"], "pct"),
        "index.held": (league["index_held"], "int"), "index.tested": (league["index_tested"], "int"),
        "index.share": (league["index_held"] / league["index_tested"], "pct"),
        "op.first": (first["change"], "sec"), "op.first_low": (first["high"], "sec"), "op.first_high": (first["low"], "sec"),
    }
    cloud9 = next(t for t in teams if t["id"] == CLOUD9)
    for c in cloud9["one_side"]:
        key = f"c9.{c['map']}"
        out |= {f"{key}.k": (c["k"], "int"), f"{key}.n": (c["n"], "int"), f"{key}.share": (c["k"] / c["n"], "pct"),
                f"{key}.others": (c["others"], "pct"), f"{key}.teams": (c["teams"], "int"), f"{key}.above": (c["above"], "int"),
                f"{key}.matches": (c["matches"], "int"), f"{key}.chance": (c["chance"], "pct")}
    sensitivity = web.parent / "sensitivity.json"  # from tools/sensitivity.py
    if sensitivity.exists():
        variants = json.loads(sensitivity.read_text(encoding="utf-8"))
        for name, v in variants.items():
            out[f"sens.{name}.gap"] = (v["gap"], "pts1")
            for row, r in v["rows"].items():
                out |= {f"sens.{name}.{row}.promised": (r["promised"], "pct"), f"sens.{name}.{row}.happened": (r["happened"], "pct")}
        out["sens.max_gap"] = (max(v["gap"] for v in variants.values()), "pts1")
    return {key: FORMATS[fmt](value) for key, (value, fmt) in out.items()}


def update(text, known):
    """The text with every marked number set from `known`, and the differences found as (name, written, computed)."""
    found = []

    def put(m):
        key, value = m["key"], m["value"]
        if key not in known:
            found.append((key, value, None))
            return m[0]
        if value != known[key]:
            found.append((key, value, known[key]))
        return f"<!--n:{key}-->{known[key]}"

    return MARK.sub(put, text), found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--web", type=Path, default=ROOT / "derived" / "web")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--plain", type=Path, help="print this file without the markers")
    a = ap.parse_args()
    if a.plain:
        sys.stdout.reconfigure(encoding="utf-8")
        print(re.sub(r"<!--n:[\w.]+-->", "", a.plain.read_text(encoding="utf-8")))
        return
    known = facts(a.web)
    bad = 0
    for path in (p for p in DOCS if p.exists()):
        text = path.read_text(encoding="utf-8")
        new, found = update(text, known)
        for key, written, computed in found:
            name = path.relative_to(ROOT)
            if computed is None:
                print(f"{name}: unknown number name {key!r}")
                bad += 1
            else:
                print(f"{name}: {key} is {written}, the pipeline says {computed}" + (" (fixed)" if a.write else ""))
                bad += not a.write
        if a.write and new != text:
            path.write_text(new, encoding="utf-8", newline="")
    print("documents match the pipeline" if not bad else f"{bad} problem(s)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
