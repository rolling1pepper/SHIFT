"""The Operator module on synthetic rounds."""
import pytest

from pipeline.export import SCHEMAS, check_aggregate
from pipeline.sniper import build, buys, holding, possession, positions
from pipeline.zones import MapZones

T, O = ["t1", "t2", "t3", "t4", "t5"], ["o1", "o2", "o3", "o4", "o5"]


@pytest.fixture
def zones():
    def callout(region, name, x):
        return {"superRegionName": region, "regionName": name, "location": {"x": x, "y": 0}}

    callouts = [callout("Defender Side", "Spawn", -3000), callout("A", "Site", 0), callout("B", "Site", 10000),
                callout("Attacker Side", "Spawn", 20000)]
    return {"m": MapZones("m", callouts, [(0, 0), (1, 0), (10000, 0), (10001, 0)])}


def make(series=0, number=1, holder="t1", end=None, dead=(), x=100, plant=40, loadout=25000):
    """T defends with an Operator in the hands of `holder`."""
    kills = [{"t": 25.0, "k": "o1" if v in T else "t1", "kt": "O" if v in T else "T", "v": v, "vt": "", "w": None} for v in dead]
    weapon = {p: "vandal" for p in T + O} | ({holder: "operator"} if holder else {})
    return {"series": f"s{series}", "date": f"2026-01-{series + 1:02d}T00", "game": f"g{series}", "map": "m",
            "round": f"round-{number}", "att": "O", "def": "T", "winner": "T", "loadout": {"T": loadout, "O": 25000},
            "plant": {"t": plant, "x": 0, "y": 0}, "kills": kills,
            "players": {p: {"team": "T" if p in T else "O", "agent": "jett", "weapon": weapon[p]} for p in T + O},
            "snipers": {holder: ["operator"]} if holder else {}, "snipers_end": {p: ["operator"] for p in (end or [])},
            "snaps": {t: {p: [x, 0] for p in T + O} for t in ("10", "20", "30", "40")}}


def test_only_full_buys_count():
    rows = buys([make(), make(number=2, holder=None), make(number=3, holder=None, loadout=5000)])
    assert [x.hit for x in rows[("T", "def", "m")]] == [True, False]


def test_holder_share_counts_rounds_on_the_server():
    absent = make(number=2, holder="t2")
    del absent["players"]["t1"]
    rows = holding([make(), absent])
    assert [x.hit for x in rows[("T", "t1")]] == [True]
    assert [x.hit for x in rows[("T", "t2")]] == [False, True]


def test_position_stops_when_the_holder_dies():
    assert [p[4] for p in positions([make(dead=["t1"])])] == ["10", "20"]


@pytest.mark.parametrize("end, outcome", [(["t2"], "died_mate"), (["o3"], "died_enemy"), ([], "died_lost"), (["t1"], "died_lost")])
def test_what_happens_when_the_holder_dies(end, outcome):
    c = possession([make(dead=["t1"], end=end)])["T"]
    assert (c["rounds"], c["died"], c[outcome]) == (1, 1, 1)


def test_hand_over_between_rounds_stops_at_the_half():
    def after(number):
        return possession([make(number=number, end=["t1"]), make(number=number + 1, holder="t2")])["T"]

    assert (after(3)["survived"], after(3)["next_mate"]) == (1, 1)
    assert after(12)["survived"] == 0


def test_build_scores_claims_and_passes_the_allowlist(zones):
    rounds = [make(s, n, holder="t1" if n % 4 else None, end=["t1"]) for s in range(10) for n in range(1, 13)]
    teams, league = build(rounds, zones)
    buy = next(b for b in teams["T"]["buys"] if b["side"] == "def")
    assert (buy["k"], buy["n"], buy["matches"], buy["later_k"], buy["later_n"]) == (90, 120, 10, 36, 48)
    assert 0.5 < buy["chance"] < 0.75
    holder, = teams["T"]["holders"]
    assert (holder["player"], holder["k"], holder["n"]) == ("t1", 90, 90) and holder["chance"] < 1
    total = next(row for row in teams["T"]["spots"] if row[2] and row[3] == 20 and row[4] == -1)
    assert total == ["m", "def", "t1", 20, -1, 90, 10]
    check_aggregate(league, SCHEMAS["league"]["operator"])
    check_aggregate(teams["T"], SCHEMAS["team"]["operator"])
