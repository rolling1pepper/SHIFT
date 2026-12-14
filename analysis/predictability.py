"""Is repeating a defensive setup a personal trait? Uses the product's definitions (pipeline zones and abilities).

Setup = every placeable ability a defender used in the buy phase or the first 5 s, as a set of callout zones.
Raw: correlate a player-ability's repeat rate between two random halves of its matches.
Adjusted: first subtract the repeat rate of all other players on the same ability and map.

Usage: python -m pipeline extract, then python analysis/predictability.py
"""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import config  # noqa: E402
from pipeline.abilities import ABILITIES, is_placeable  # noqa: E402
from pipeline.dataset import load_dataset  # noqa: E402
from pipeline.utility import phase  # noqa: E402
from pipeline.zones import build_zones  # noqa: E402
from robustness import PLACEABLE as FIRST_STUDY, adjust, report  # noqa: E402


def transitions(rounds, zones, abilities):
    """(player, ability, map, series, repeated) for each pair of consecutive defense rounds."""
    seqs = defaultdict(dict)
    for r in rounds:
        used = defaultdict(set)
        for c in r["casts"]:
            if c["team"] == r["def"] and c["ab"] in abilities and c["x"] is not None and phase(c, None) == "setup":
                used[(c["pid"], c["ab"])].add(zones[r["map"]].zone_index(c["x"], c["y"]))
        for (pid, ab), cells in used.items():
            seqs[(pid, ab, r["map"], r["series"], r["game"])][int(r["round"].split("-")[1])] = cells
    return [(pid, ab, m, series, float(cells == seq[n - 1]))
            for (pid, ab, m, series, _), seq in seqs.items() for n, cells in seq.items() if n - 1 in seq]


def main():
    data = load_dataset(config.ROUNDS_DIR, config.DATA_DIR)
    zones = build_zones(data.rounds, json.loads(config.MAPS_JSON.read_text(encoding="utf-8")))
    for label, abilities in (("first study: 11 abilities", FIRST_STUDY),
                             ("product: all placeable", {a for a in ABILITIES if is_placeable(a)})):
        rng = np.random.default_rng(0)
        trans = transitions(data.rounds, zones, abilities)
        print(f"\n{label}: {len(trans)} transitions, setup repeated in {np.mean([t[4] for t in trans]):.0%}")
        report("raw, per player-ability", [((p, a), s, v) for p, a, _, s, v in trans], 25, rng)
        report("adjusted for ability + map", [((p, a), s, v) for p, a, _, s, v in adjust(trans)], 25, rng)
        by_ability = defaultdict(list)
        for t in trans:
            by_ability[t[1]].append(t[4])
        print("  repeat rate:", ", ".join(f"{a} {np.mean(v):.0%} (n={len(v)})" for a, v in
                                          sorted(by_ability.items(), key=lambda kv: -np.mean(kv[1])) if len(v) >= 200))


if __name__ == "__main__":
    main()
