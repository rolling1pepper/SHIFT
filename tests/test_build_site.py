"""The last check before anything is published."""
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("build_site", Path(__file__).parent.parent / "tools" / "build_site.py")
build_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_site)

COVERAGE = {"matches": 3, "maps": 3, "rounds": 60, "first": "2026-01-01", "last": "2026-02-01"}


def team(zone_matches=3, casts=3):
    return {"id": "1", "name": "T", "coverage": COVERAGE, "players": {},
            "utility": {"contexts": [], "zone_fields": ["rounds", "matches"], "zones": [[5, zone_matches]],
                        "bin_fields": ["casts"], "bins": [[casts]]},
            "predictability": {"repeat": [], "usual": []}, "tells": {"cues": [], "sites": []}, "one_side": [],
            "operator": {"buys": [], "holders": [], "leans": [], "spots": [], "possession": {}}}


@pytest.fixture
def site(tmp_path):
    (tmp_path / "teams").mkdir()
    (tmp_path / "index.html").write_text("<p>SHIFT</p>", encoding="utf-8")

    def write(name, content):
        (tmp_path / name).write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return build_site.check(tmp_path)[0]
    return write


def test_aggregates_pass(site):
    assert site("teams/1.json", team()) == []


@pytest.mark.parametrize("name, content", [
    ("teams/1.json", team(zone_matches=2)),
    ("teams/1.json", team(casts=1)),
    ("teams/1.json", {**team(), "rounds": []}),
    ("rounds.json", {}),
    ("notes.txt", "x"),
    ("data.woff2", "x"),  # only the typeface itself may be binary
    ("index.html", "http://localhost:5173"),
    ("index.html", "00000000-0000-4000-8000-000000000000"),
])
def test_everything_else_is_refused(site, name, content):
    assert len(site(name, content)) == 1
