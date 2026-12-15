"""Pipeline tests on synthetic data (no licensed data in the repository)."""
import json

import numpy as np
import pytest

from pipeline.abilities import ABILITIES, FUNCTIONS, PLACEMENTS, is_placeable
from pipeline.export import SCHEMAS, check_aggregate
from pipeline.extract import floor_cells, parse_rounds
from pipeline.floor import area, floor_grid, floor_plan, rings
from pipeline.utility import phase, team_utility
from pipeline.zones import MapZones


def callout(region, name, x, y):
    return {"superRegionName": region, "regionName": name, "location": {"x": x, "y": y}}


@pytest.fixture
def zones():
    callouts = [callout("A", "Site", 2000, 0), callout("A", "Main", 1000, 0), callout("B", "Site", 10000, 0),
                callout("Mid", "Top", 5000, 0)]
    plants = [(0, 10), (0, -10), (10, 0), (9000, 10), (9000, -10), (8990, 0)]
    return {"testmap": MapZones("testmap", callouts, plants)}


def test_site_callouts_move_to_plants(zones):
    z = zones["testmap"]
    assert z.zone(100, 0) == "A Site"  # the nearest raw callout would be "A Main"
    assert z.zone(900, 0) == "A Main"
    assert (z.site(1000, 0), z.site(8000, 0)) == ("A", "B")


def test_three_site_map_needs_three_site_callouts():
    with pytest.raises(ValueError, match="expected 3"):
        MapZones("haven", [callout("A", "Site", 0, 0), callout("B", "Site", 9, 0)], [(0, 0)] * 5)


def cast(**kw):
    return {"t": 10, "buy": False, "pid": "p1", "team": "T", "ab": "trapwire", "x": 0, "y": 0, **kw}


def test_phase_boundaries():
    plant = {"t": 40}
    assert phase(cast(t=-3, buy=True), None) == "setup"
    assert phase(cast(t=5), None) == "setup"
    assert phase(cast(t=20), None) == "early"
    assert phase(cast(t=39), plant) == "mid"
    assert phase(cast(t=40), plant) == "post"


def make_round(i, series="s1", casts=()):
    return {"series": series, "game": f"g-{series}", "map": "testmap", "round": f"round-{i}", "att": "O", "def": "T",
            "date": "2026-01-01", "plant": None, "casts": list(casts),
            "players": {"p1": {"team": "T", "agent": "cypher"}, "q1": {"team": "O", "agent": "jett"}}}


def utility(rounds, zones, min_matches=1):
    return team_utility(rounds, "T", zones, {f"g-s{i}": "12.0" for i in range(9)}, min_matches)


def test_k_counts_rounds_not_casts(zones):
    out = utility([make_round(1, casts=[cast(t=1), cast(t=2), cast(t=30)]), make_round(2),
                   make_round(3, casts=[cast(team="O", pid="q1")])], zones)
    assert [(c["patch"], c["comp"], c["rounds"]) for c in out["contexts"]] == [
        ("", [], 3), ("", ["cypher"], 3), ("12.0", [], 3), ("12.0", ["cypher"], 3)]
    assert out["contexts"][0]["players"] == [["p1", "cypher", 3, 1]]
    assert len(out["zones"]) == 4  # one per context
    row = dict(zip(out["zone_fields"], out["zones"][0]))
    assert (row["context"], row["rounds"], row["rounds_setup"], row["rounds_mid"]) == (0, 1, 1, 1)


def test_match_counts(zones):
    out = utility([make_round(i, s, [cast(t=10 if s == "s1" else 30)] if s != "s3" else []) for s in ("s1", "s2", "s3") for i in (1, 2)], zones)
    assert out["contexts"][0]["matches"] == 3
    row = dict(zip(out["zone_fields"], out["zones"][0]))
    assert [row[f] for f in ("rounds", "matches", "matches_early", "matches_mid", "matches_post")] == [4, 2, 1, 1, 0]


def test_nothing_from_fewer_than_three_matches_is_exported(zones):
    def out(n, late=0):
        rounds = [make_round(1, f"s{i}", [cast(), *([cast(t=30)] if i < late else [])]) for i in range(n)]
        return team_utility(rounds, "T", zones, {f"g-s{i}": "12.0" for i in range(9)})

    two, three = out(2), out(3, late=2)
    assert two["zones"] == two["bins"] == []
    assert [(c["patch"], c["comp"], c["matches"]) for c in two["contexts"]] == [("", [], 2)]  # the map itself is still listed
    row = dict(zip(three["zone_fields"], three["zones"][0]))
    assert (row["rounds"], row["rounds_early"], row["rounds_mid"], row["matches_mid"]) == (3, 3, 0, 0)  # "mid" had two matches
    cell = dict(zip(three["bin_fields"], three["bins"][0]))
    assert (cell["casts"], cell["casts_early"], cell["casts_mid"]) == (5, 3, 0)


@pytest.mark.parametrize("bad", [
    {"series_id": "1"},
    {"utility": {"casts": []}},
    {"utility": {"contexts": [{"map": "lotus", "round": 3}]}},
    {"utility": {"zones": [[0, "2026-01-01T10:00:00Z"]]}},
    {"players": {"00000000-0000-4000-8000-000000000000": "x"}},
])
def test_only_allowed_aggregates_are_published(bad):
    with pytest.raises(ValueError):
        check_aggregate(bad, SCHEMAS["team"])


def test_real_output_passes_the_allowlist(zones):
    out = utility([make_round(1, f"s{i}", [cast()]) for i in range(3)], zones)
    check_aggregate({"id": "T", "name": "Team", "players": {"p1": "One"}, "utility": out}, SCHEMAS["team"])


def test_ability_table():
    assert {a["placement"] for a in ABILITIES.values()} == set(PLACEMENTS)
    assert {a["function"] for a in ABILITIES.values()} == {*FUNCTIONS, None}
    for ability, function in (("spycam", "recon"), ("cyber-cage", "smoke"), ("poison-cloud", "smoke"),
                              ("nanoswarm", "stall")):
        assert is_placeable(ability) and ABILITIES[ability]["function"] == function
    traps = {a for a, v in ABILITIES.items() if v["function"] == "trap"}
    assert traps == {"trapwire", "alarmbot", "trademark", "sonic-sensor", "shear", "turret", "chokehold"}
    assert all(is_placeable(a) for a in traps)
    flagged = {a for a, v in ABILITIES.items() if v["throw_origin"]}
    assert flagged == {"chokehold", "nanoswarm", "razorvine", "cyber-cage", "poison-cloud", "toxic-screen", "arc-rose"}
    assert flagged == {a for a, v in ABILITIES.items() if v["position_note"]}
    assert all(is_placeable(a) for a in flagged)


def feed(game_id):
    """One round: buy-phase trapwire, plant, kill, win."""
    def player(pid, agent, items, status="active"):
        return {"id": pid, "participationStatus": status, "character": {"id": agent}, "inventory": {"items": [{"id": i} for i in items]}}

    state = {"games": [{"id": game_id, "map": {"name": "testmap"}, "teams": [
        {"id": "T", "side": "defender", "loadoutValue": 20000, "players": [
            player("p1", "cypher", ["operator"]), player("p2", "sova", [], "inactive")]},
        {"id": "O", "side": "attacker", "loadoutValue": 3000, "players": [player("q1", "jett", ["melee"])]}]}]}
    where = {"teamId": "T", "game": {"position": {"x": 1, "y": 2}}}

    def envelope(sec, kind, actor, target=None, full=False):
        return json.dumps({"occurredAt": f"2026-01-01T00:00:{sec:02d}Z", "events": [
            {"type": kind, "actor": actor, "target": target or {"id": "x"}, "includesFullState": full,
             "seriesState": state if full else {"games": [{"id": game_id}]}}]})

    kill = {"id": "p1", "state": where, "stateDelta": {"round": {"weaponKills": {"operator": 1}}}}
    return [envelope(0, "round-started-freezetime", {"id": "round-1"}, full=True),
            envelope(10, "player-used-ability", {"id": "p1", "state": where}, {"id": "trapwire"}),
            envelope(30, "round-ended-freezetime", {"id": "round-1"}, full=True),
            envelope(50, "player-completed-plantBomb", {"id": "q1", "state": where}),
            envelope(55, "player-killed-player", kill, {"id": "q1"}),
            envelope(56, "team-won-round", {"id": "T"})]


def test_parse_round():
    rounds = parse_rounds(feed("g1"), "s1", {"g1"})
    assert len(rounds) == 1
    r = rounds[0]
    assert (r["att"], r["def"], r["winner"], r["plant"]["t"]) == ("O", "T", "T", 20)
    assert (r["casts"][0]["buy"], r["casts"][0]["t"]) == (True, -20)
    assert r["players"]["p1"] == {"team": "T", "agent": "cypher", "weapon": "operator"}
    assert r["players"]["q1"]["weapon"] is None
    assert "p2" not in r["players"]  # inactive substitute
    assert (r["kills"][0]["w"], r["kills"][0]["t"]) == ("operator", 25)


def test_floor_cells_are_moved_out_of_the_rounds():
    state = json.loads(feed("g1")[0])
    for team in state["events"][0]["seriesState"]["games"][0]["teams"]:
        for player in team["players"]:
            player["position"] = {"x": 120, "y": -10}
    state["events"][0]["type"] = "anything"
    lines = feed("g1")
    rounds = parse_rounds([lines[0], json.dumps(state), *lines[1:]], "s1", {"g1"})
    assert floor_cells(rounds) == {"testmap": [(2, -1)]}
    assert "floor" not in rounds[0]


def test_rings_trace_the_outline_and_the_hole():
    field = np.zeros((12, 12))
    field[2:10, 2:10] = 1
    field[5:7, 5:7] = 0
    outer, hole = sorted(rings(field), key=lambda r: -abs(area(r)))
    assert area(outer) * area(hole) < 0
    assert (abs(area(outer)), abs(area(hole))) == (63.5, 3.5)  # 64 and 4 with cut corners


def test_floor_needs_three_matches_and_drops_stray_islands():
    cells = {(i, j): 5 for i in range(20) for j in range(20)}
    cells |= {(i, j): 2 for i in range(30, 50) for j in range(20)}  # seen in too few matches
    cells |= {(i, j): 5 for i in range(400, 420) for j in range(20)}  # nowhere near a callout
    grid = floor_grid(cells, 20, np.array([[500.0, 500.0]]))
    assert grid.mask.sum() == 400


def test_floor_plan():
    cells = {(i, j): 5 for i in range(-10, 190) for j in range(-10, 10)}
    plants = [(x, y) for x in (0, 300, 9000) for y in (-200, 0, 200)] + [(9200, 100)]
    callouts = [callout("A", "Site", 2000, 0), callout("A", "Main", 1000, 0), callout("B", "Site", 10000, 0),
                callout("Mid", "Top", 5000, 0)]
    plan = floor_plan(MapZones("testmap", callouts, plants).use_floor(cells, 20))
    assert len(plan["floor"]) == 1 and set(plan["site_areas"]) == {"A", "B"}
    assert all(-500 <= x <= 9500 and -500 <= y <= 500 for x, y in plan["labels"])
    assert all(len(shape) == 1 and len(shape[0]) >= 4 for shape in plan["zone_shapes"])
    check_aggregate({"testmap": {"zones": [], "sites": {}, **plan}}, SCHEMAS["maps"])


def walled_floor():
    """Two rooms side by side with a wall between them, joined by a door far to the south."""
    cells = {(i, j): 5 for i in range(0, 41) for j in range(0, 40)}
    for i in range(19, 22):
        for j in range(5, 40):
            del cells[(i, j)]
    return cells


def test_zones_are_measured_on_foot():
    # "West" is nearer in a straight line to the east room's north end, but the wall is in the way.
    callouts = [callout("A", "Site", 500, 1800), callout("West", "Room", 900, 1900), callout("East", "Room", 1600, 300),
                callout("B", "Site", 1900, 1800)]
    plants = [(500, 1800), (510, 1800), (500, 1810), (1900, 1800), (1910, 1800), (1900, 1810)]
    z = MapZones("testmap", callouts, plants)
    assert z.zone(1150, 1900) == "West Room"  # straight line, through the wall
    z.use_floor(walled_floor(), 20)
    assert z.zone(1150, 1900) == "B Site"  # on foot: the east room
    assert z.zone(900, 1900) == "West Room"


def test_plant_area_belongs_to_its_site():
    # "A Main" stands at the edge of the plants: nearest on foot it would take the east end of the site.
    cells = {(i, j): 5 for i in range(-20, 190) for j in range(-10, 10)}
    plants = [(x, y) for x in range(-200, 500, 100) for y in (-400, 0, 400)] + [(9000, 0), (9100, 0), (9000, 100)]
    callouts = [callout("A", "Site", 0, 0), callout("A", "Main", 650, 0), callout("B", "Site", 9000, 0)]
    z = MapZones("testmap", callouts, plants)
    assert z.zone(450, 0) == "A Main"  # in a straight line
    z.use_floor(cells, 20)
    assert z.zone(450, 0) == "A Site"
    assert z.zone(1500, 0) == "A Main"


def test_zone_shapes_share_their_borders():
    from pipeline.floor import walking_zones, zone_shapes
    grid = floor_grid(walled_floor(), 20, np.array([[500.0, 1800.0]]))
    points = np.array([[500.0, 1800.0], [1000.0, 300.0], [1900.0, 1800.0]])
    shapes = zone_shapes(grid, walking_zones(grid, points), 3)
    corners = [{tuple(p) for ring in shape for p in ring} for shape in shapes]
    # Where two zones meet, their outlines use the very same corners.
    assert corners[0] & corners[1] and corners[1] & corners[2]
    assert sum(len(ring) for shape in shapes for ring in shape) < 60  # straight borders, not staircases


def test_restarted_round_counts_once():
    aborted = feed("g1")[:3]
    rounds = parse_rounds(aborted + feed("g1"), "s1", {"g1"})
    assert len(rounds) == 1
    assert rounds[0]["winner"] == "T"


def test_invalid_session_is_dropped():
    assert parse_rounds(feed("g1"), "s1", set()) == []
    assert len(parse_rounds(feed("bad") + feed("g1"), "s1", {"g1"})) == 1
