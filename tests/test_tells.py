"""Attack tells on synthetic data."""
import numpy as np
import pytest

from pipeline.export import SCHEMAS, check_aggregate
from pipeline.tells import League, attacks, build, find_cues, trust
from pipeline.zones import MapZones


@pytest.fixture
def zones():
    def callout(region, name, x):
        return {"superRegionName": region, "regionName": name, "location": {"x": x, "y": 0}}

    callouts = [callout("A", "Site", 0), callout("A", "Main", 2000), callout("Mid", "Top", 5000),
                callout("B", "Main", 8000), callout("B", "Site", 10000)]
    return {"m": MapZones("m", callouts, [(0, 0), (1, 0), (10000, 0), (10001, 0)])}


def attack(series, team, x, site, t=10, plant=40, ab="sky-smoke"):
    return {"series": f"{team}{series}", "date": f"2026-01-{series + 1:02d}", "map": "m", "att": team, "def": "D",
            "plant": {"t": plant, "x": 0 if site == "A" else 10000, "y": 0},
            "casts": [{"t": t, "buy": False, "pid": "p", "team": team, "ab": ab, "x": x, "y": 0}]}


def test_cue_must_be_early_and_well_before_the_plant(zones):
    def cues(**kw):
        return attacks([attack(0, "T", 2000, "A", **kw)], zones)[("T", "m")][0].cues

    assert cues() == {("sky-smoke", 1)}
    assert cues(t=21) == set()
    assert cues(t=10, plant=19) == set()


def rounds(matches=10):
    """Every team plants where its utility came from, half the time on each site."""
    return [attack(s, team, 2000 if site == "A" else 8000, site)
            for team in "TUV" for s in range(matches) for site in "AB" for _ in range(3)]


def test_clear_cue_becomes_a_tell_and_is_scored(zones):
    teams, league = build(rounds(), zones)
    cue = next(c for c in teams["T"]["cues"] if c["site"] == "A")
    assert (cue["zone"], cue["k"], cue["n"], cue["matches"]) == (1, 30, 30, 10)
    assert cue["chance"] > 0.9 and cue["usual"] == 0.5 and (cue["later_k"], cue["later_n"]) == (12, 12)
    assert league["happened"] == 1 and league["promised"] <= 1 and league["above_usual"] == league["above_usual_tested"] == 6
    assert league["trust"]["m"]["A"] == {"right": 90, "rounds": 90}
    assert [(c["zone"], c["site"], c["k"], c["n"]) for c in league["common"]["m"]] == [(1, "A", 90, 90), (3, "B", 90, 90)]
    check_aggregate(league, SCHEMAS["league"]["tells"])
    check_aggregate(teams["T"], SCHEMAS["team"]["tells"])


def test_utility_at_one_site_never_announces_the_other(zones):
    fakes = [attack(s, t, 2000, "B") for t in "TU" for s in range(10)] + [
        attack(s, t, 5000, "A", ab="hot-hands") for t in "TU" for s in range(10)]
    teams, _ = build(fakes, zones)
    assert {(c["ability"], c["site"]) for c in teams["T"]["cues"]} == {("hot-hands", "A")}
    assert trust(attacks(fakes, zones), zones)["m"]["A"]["right"] == 0


def test_raising_a_rare_site_is_not_enough(zones):
    mixed = [attack(s, t, x, site) for t in "TU" for s in range(10)
             for x, site in [(2000, "A")] * 2 + [(2000, "B")] * 3 + [(8000, "B")] * 10]
    teams, _ = build(mixed, zones)  # A after the cue: 40% against 13% usually, but B is still more likely
    assert "A" not in {c["site"] for c in teams["T"]["cues"]}


def test_the_team_itself_must_show_the_tell(zones):
    others = [attack(s, t, 2000 if a else 8000, "A" if a else "B") for t in "UVW" for s in range(10) for a in (0, 1) * 3]
    own = [attack(s, "T", 2000, site) for s in range(4) for site in "AB"]
    teams, _ = build(others + own, zones)
    assert teams["T"]["cues"] == [] and teams["U"]["cues"]


def test_random_utility_gives_no_tell(zones):
    rng = np.random.default_rng(0)
    noise = [attack(s, t, float(rng.choice([2000, 5000, 8000])), str(rng.choice(["A", "B"])))
             for t in "TUVW" for s in range(20) for _ in range(6)]
    teams, _ = build(noise, zones)
    assert sum(len(t["cues"]) for t in teams.values()) <= 1


def test_others_leave_the_team_and_the_future_out(zones):
    groups = attacks(rounds(4) + [attack(9, "U", 2000, "B")] * 50, zones)
    league = League(groups)
    half = {"A": 0.5, "B": 0.5}
    early = league.after("m", ("sky-smoke", 1), "AB", "T", half, before="2026-01-05")
    late = league.after("m", ("sky-smoke", 1), "AB", "T", half)
    assert early["A"] > 0.8 > 0.5 > late["A"]
    assert league.after("m", ("sky-smoke", 1), "AB", "U", half)["A"] > 0.8


def test_cue_needs_three_matches(zones):
    groups = attacks(rounds(2) * 5, zones)
    assert find_cues(groups, League(groups), zones, tested=False) == []
