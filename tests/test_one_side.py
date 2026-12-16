"""One-sided defenses on synthetic rounds."""
import pytest

from pipeline.export import SCHEMAS, check_aggregate
from pipeline.one_side import AGENTS, build, starts
from pipeline.zones import MapZones

SPOT = {"A": 100, "B": 9900, "Mid": 5000}


@pytest.fixture
def zones():
    def callout(region, name, x):
        return {"superRegionName": region, "regionName": name, "location": {"x": x, "y": 0}}

    callouts = [callout("A", "Site", 0), callout("Mid", "Top", 5000), callout("B", "Site", 10000)]
    return {"m": MapZones("m", callouts, [(0, 0), (1, 0), (10000, 0), (10001, 0)])}


def make(team, series, number, trap, camera, hit="A", winner=None):
    def cast(ab, where):
        return {"t": 1, "buy": False, "pid": f"{team}-p", "team": team, "ab": ab, "x": SPOT[where], "y": 0}

    return {"series": f"{team}{series}", "date": f"2026-01-{series + 1:02d}", "map": "m", "round": f"round-{number}", "def": team,
            "att": "O", "winner": winner or team, "plant": {"t": 40, "x": SPOT[hit], "y": 0}, "snaps": {}, "players": {},
            "loadout": {team: 20000, "O": 20000},
            "casts": [cast("trapwire", trap)] + ([cast("spycam", camera)] if camera else [])}


def test_agents_have_at_least_two_gadgets():
    assert "cypher" in AGENTS and "deadlock" not in AGENTS and "jett" not in AGENTS


def test_one_sided_means_every_gadget_at_one_site(zones):
    def side(*args):
        rows = starts([make("T", 0, 1, *args)], zones)
        return rows[("T", "m", "cypher")][0].side if rows else "no start"

    assert side("A", "A") == "A"
    assert side("A", "B") is None and side("A", "Mid") is None
    assert side("A", None) == "no start"


def test_habit_is_found_compared_and_scored(zones):
    rounds = [make("T", s, n, "A", "A", hit="AB"[n % 2], winner="TO"[n % 2]) for s in range(5) for n in range(8)]
    rounds += [make(t, s, n, "A", "AB"[n % 4 > 0]) for t in "UVW" for s in range(5) for n in range(8)]
    teams, league = build(rounds, zones)
    claim, = teams["T"]
    assert (claim["agent"], claim["site"], claim["k"], claim["n"], claim["matches"]) == ("cypher", "A", 40, 40, 5)
    assert (claim["teams"], claim["above"], claim["later_k"], claim["later_n"]) == (3, 0, 16, 16)
    assert 0.25 < claim["others"] < 0.3 < claim["chance"] < 1
    assert (claim["won_there"], claim["won_elsewhere"]) == ([20, 20], [0, 20])
    assert set(teams) == {"T"}
    check_aggregate(claim, SCHEMAS["team"]["one_side"])
    check_aggregate(league, SCHEMAS["league"]["one_side"])


def test_payoff_compares_equal_kits_only(zones):
    rounds = []
    for s in range(6):
        for n in range(8):
            one_sided = n % 2 == 0
            rounds.append(make("T", s, n, "A", "A" if one_sided else "B", hit="B", winner="O" if one_sided else "T"))
    poor = make("T", 0, 9, "A", "A", hit="B", winner="T")  # nothing to compare with at this price
    poor["loadout"] = {"T": 4000, "O": 20000}
    _, league = build(rounds + [poor], zones)
    assert league["payoff"]["elsewhere"]["change"] == -1 and league["payoff"]["elsewhere"]["rounds"] == 24
    assert "there" not in league["payoff"]


def test_headline_is_the_largest_lift_per_team():
    from pipeline.one_side import headlines
    # (key, site, k, n, usual, later k, later n): team T has two claims, U one
    marked = [(("T", "m", "cypher"), "A", 12, 15, 0.3, 6, 10), (("T", "m2", "cypher"), "B", 9, 15, 0.4, 2, 10),
              (("U", "m", "cypher"), "A", 10, 15, 0.3, 5, 10)]
    h = headlines(marked, 10)
    assert h["tested"] == 2 and h["rounds"] == 20 and h["happened"] == 0.55 and h["others"] == 0.3
    assert h["above_others"] == 2
    assert headlines([], 10)["tested"] == 0
