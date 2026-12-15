"""Build the public site in web/dist and refuse anything that is not an aggregate. Publishes nothing.

Usage: python tools/build_site.py      (after `python -m pipeline all`)
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.config import MIN_MATCHES, WEB_DIR  # noqa: E402
from pipeline.export import SCHEMAS, check_aggregate  # noqa: E402

DIST = ROOT / "web" / "dist"
OG = ROOT / "web" / "static" / "og.png"
EXPECTED = re.compile(r"^(index\.html|\.nojekyll|og\.png|assets/[\w-]+\.(js|css)|assets/overpass-[\w-]+\.woff2|(index|maps|league)\.json|teams/\d+\.json)$")
SECRETS = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}|occurredAt|GRID_API_KEY|[A-Z]:\\\\?Users|localhost")
MAX_MB = 25


def rows(team, table):
    fields = team["utility"][f"{table[:-1]}_fields"]
    return [dict(zip(fields, r)) for r in team["utility"][table]]


def too_small(team):
    """Claims about a place, player or habit with fewer than MIN_MATCHES matches behind them."""
    op = team["operator"]
    counted = [*rows(team, "zones"), *team["predictability"]["repeat"], *team["predictability"]["usual"],
               *team["tells"]["cues"], *team["tells"]["sites"], *op["buys"], *op["holders"], *op["leans"], *team["one_side"],
               *({"matches": s[-1]} for s in op["spots"]),
               *(c for c in team["utility"]["contexts"] if c["patch"] or c["comp"])]
    bad = [c for c in counted if c["matches"] < MIN_MATCHES]
    # The export keeps no match count per grid cell; with MIN_MATCHES matches a cell has at least as many casts.
    return bad + [b for b in rows(team, "bins") if b["casts"] < MIN_MATCHES]


def check(dist):
    problems, files = [], [p for p in dist.rglob("*") if p.is_file()]
    for path in files:
        name = path.relative_to(dist).as_posix()
        if not EXPECTED.match(name):
            problems.append(f"unexpected file: {name}")
            continue
        if name.endswith(".woff2"):  # the typeface: binary, nothing of ours inside
            continue
        if name == "og.png":  # the link preview: must be our own picture from web/static, byte for byte
            if path.read_bytes() != OG.read_bytes():
                problems.append(f"{name}: differs from {OG.relative_to(ROOT).as_posix()}")
            continue
        text = path.read_text(encoding="utf-8")
        if found := SECRETS.search(text):
            problems.append(f"{name}: contains {found.group()!r}")
        if name.endswith(".json"):
            data = json.loads(text)
            team = name.startswith("teams/")
            try:
                check_aggregate(data, SCHEMAS["team" if team else path.stem])
            except ValueError as e:
                problems.append(f"{name}: {e}")
            if team and (small := too_small(data)):
                problems.append(f"{name}: {len(small)} rows from fewer than {MIN_MATCHES} matches, e.g. {small[0]}")
    size = sum(p.stat().st_size for p in files) / 1e6
    if size > MAX_MB:
        problems.append(f"{size:.0f} MB, more than the {MAX_MB} MB expected of aggregates")
    return problems, files, size


def main():
    if not (WEB_DIR / "index.json").exists():
        sys.exit("No data: run `python -m pipeline all` first.")
    shutil.rmtree(DIST, ignore_errors=True)
    subprocess.run([shutil.which("npm"), "run", "build"], cwd=ROOT / "web", check=True, stdout=subprocess.DEVNULL)
    (DIST / ".nojekyll").touch()  # GitHub Pages: serve the files as they are
    problems, files, size = check(DIST)
    if problems:
        shutil.rmtree(DIST)  # a build that failed the check must not lie around ready to be published
        sys.exit("NOT SAFE TO PUBLISH, build removed:\n" + "\n".join(problems[:20]))
    print(f"OK: {len(files)} files, {size:.1f} MB in {DIST}. Aggregates only, every place and habit from {MIN_MATCHES}+ matches.")


if __name__ == "__main__":
    main()
