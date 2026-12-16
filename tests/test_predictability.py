"""The predictability index on synthetic data."""
import numpy as np
import pytest

from pipeline.export import SCHEMAS, check_aggregate
from pipeline.predictability import (Baseline, Setup, Transition, UsualSetups, adaptation, build, calibration, claim_status,
                                     index_of, repeat_claims, setup_sequences, split_by_match, transitions)
from pipeline.zones import MapZones


def half(*cells, won=True, hit=None):
    return [Setup(i + 1, frozenset(c), frozenset("A"), won, hit) for i, c in enumerate(cells)]


def key(pid="p", series="s1", date="2026-01-01", first=1):
    return pid, "trapwire", "m", series, date, first


def test_transition_needs_consecutive_rounds():
    setups = half([1], [1], [2], [2])
    del setups[1]
    assert [t.same for t in transitions({key(): setups})] == [True]  # 1->3 is not a pair, 3->4 is


def test_chance_is_the_share_of_equal_pairs():
    rows = transitions({key(): half([1], [1], [1], [2])})
    assert [t.same for t in rows] == [True, True, False]
    assert all(t.chance == pytest.approx(0.5) for t in rows)  # 3 of the 6 pairs are equal


def test_hits_in_a_row():
    rows = transitions({key(): half([1], [1], [1], [1], hit="A")})
    assert [t.hits_in_row for t in rows] == [1, 2, 3]
    assert not any(t.hit for t in transitions({key(): half([1], [1], hit="B")}))


def tr(pid, same, series="s1", date="2026-01-01"):
    return Transition(pid, "trapwire", "m", series, date, same, 0.5, True, False, 0)


def test_baseline_leaves_the_player_out():
    trans = [tr("p", True)] * 500 + [tr("q", False)] * 500
    base = Baseline(trans)
    assert base.rate("p", "trapwire", "m") < 0.05 and base.rate("q", "trapwire", "m") > 0.95


def test_index_shrinks_small_samples():
    few, many = [tr("p", True)] * 5, [tr("p", True)] * 500
    others = [tr("q", i % 2 == 0) for i in range(1000)]
    assert 0 < index_of(few, Baseline(others + few), 40) < 0.1 < 0.4 < index_of(many, Baseline(others + many), 40)


def test_split_is_chronological():
    rows = [tr("p", True, f"s{i}", f"2026-01-0{i}") for i in (5, 1, 4, 2, 3)]
    early, late = split_by_match(rows)
    assert {t.series for t in early} == {"s1", "s2", "s3"} and {t.series for t in late} == {"s4", "s5"}


def test_repeat_claim_status():
    others = [tr("q", i % 2 == 0, f"q{i % 5}", f"2025-12-0{i % 5 + 1}") for i in range(500)]

    def claim(later_same):
        rows = [tr("p", i < 3 or later_same, f"s{i}", f"2026-01-0{i + 1}") for i in range(5) for _ in range(20)]
        return next(c for c in repeat_claims(others + rows, 40) if c["player"] == "p")

    assert claim(True)["status"] == "held" and claim(True)["index"] > 0.3
    assert claim(False)["status"] == "not_held"


def test_small_early_difference_is_no_claim():
    assert [claim_status(*c) for c in ((0.03, 0.3), (-0.06, -0.01), (0.06, -0.01))] == ["no_claim", "held", "not_held"]


def test_usual_setup_needs_three_matches():
    seqs = {key(series=f"s{i}", date=f"2026-01-0{i}"): half([1], [1], [2]) for i in (1, 2)}
    assert UsualSetups(seqs).claims(10, []) == []
    seqs[key(series="s3", date="2026-01-03")] = half([1], [1], [2])
    claim, = UsualSetups(seqs).claims(10, [])
    assert (claim["zones"], claim["k"], claim["n"], claim["matches"]) == ([1], 6, 9, 3)
    assert claim["promised"] < 6 / 9


def test_random_order_shows_no_adaptation():
    rng = np.random.default_rng(1)
    seqs = {}
    for i in range(400):
        setups = half(*[[int(z)] for z in rng.integers(0, 3, 12)])
        for s in setups:
            s.won = bool(rng.integers(0, 2))
        seqs[key(series=f"s{i}")] = setups
    for name, a in adaptation(seqs, transitions(seqs)).items():
        if name not in ("hit_lost", "hits_in_row"):
            assert a["low"] < 0.01 and a["high"] > -0.01 and abs(a["observed"] - a["random"]) < 0.03, name


def test_calibration_weights_by_rounds():
    band, = calibration([(0.1, 0, 10), (0.2, 1, 30)], (0, 0.5, 1))
    assert {k: band[k] for k in ("claims", "rounds", "promised", "happened")} == {
        "claims": 2, "rounds": 40, "promised": 0.175, "happened": 0.75}
    assert 0 <= band["low"] < 0.75 < band["high"] <= 1


def test_calibration_interval_is_wide_for_few_rounds():
    few, = calibration([(0.6, 0.6, 5)], (0, 1))
    many, = calibration([(0.6, 0.6, 500)], (0, 1))
    assert few["high"] - few["low"] > 3 * (many["high"] - many["low"])
    assert many["low"] < 0.6 < many["high"]


def synthetic_rounds():
    """Two players on one team each; "p" always uses the same spot, the others move around."""
    rng = np.random.default_rng(0)
    out = []
    for s in range(10):
        for n in range(1, 13):
            casts = [{"t": 0, "buy": True, "pid": pid, "team": "T", "ab": "trapwire", "y": 0,
                      "x": 100 if pid == "p" else float(rng.choice([100, 1000, 9000]))} for pid in ("p", "q", "r")]
            out.append({"series": f"s{s}", "map": "m", "round": f"round-{n}", "att": "O", "def": "T", "winner": "T",
                        "date": f"2026-01-{s + 1:02d}", "plant": {"t": 30, "x": 0, "y": 0}, "casts": casts, "snaps": {},
                        "players": {}})
    return out


def test_build_passes_the_allowlist():
    def callout(region, name, x):
        return {"superRegionName": region, "regionName": name, "location": {"x": x, "y": 0}}

    zones = {"m": MapZones("m", [callout("A", "Site", 0), callout("A", "Main", 1000), callout("B", "Site", 9000)],
                           [(0, 0), (1, 0), (9000, 0), (9001, 0)])}
    assert len(setup_sequences(synthetic_rounds(), zones)) == 30
    # One spot never hit twice would leave a question empty; here site A is hit every round.
    rounds = synthetic_rounds()
    for r in rounds[::2]:
        r["winner"] = "O"
    claims, league = build(rounds, zones)
    best = max(claims["repeat"], key=lambda c: c["index"])
    assert best["player"] == "p" and best["status"] == "held"
    check_aggregate(league, SCHEMAS["league"])
    check_aggregate(claims, SCHEMAS["team"]["predictability"])
