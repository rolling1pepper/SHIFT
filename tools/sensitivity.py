"""Do the track records depend on our settings? Re-score every claim type with other settings.

Variants, fixed before the results were seen (Dec 16, 2026):
- split: claims learned on the first 50% or 70% of matches instead of 60%;
- pull: the strength of the pull toward the baseline forced to half or double the value fitted on early matches.
The settings of the app stay as they are; this only reports how much the track records move.
Criterion, also fixed in advance: a variant holds if "promised" and "happened" differ by at most 5 points for every claim type.

Writes derived/sensitivity.json (aggregates only), read by tools/doc_numbers.py.
Usage: python tools/sensitivity.py   (several minutes: the pipeline runs five times)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import config, one_side, predictability, sniper, tells  # noqa: E402
from pipeline.dataset import load_dataset  # noqa: E402
from pipeline.zones import build_zones  # noqa: E402

OUT = config.DERIVED / "sensitivity.json"
GAP = 0.05
VARIANTS = {"base": (0.6, None), "split50": (0.5, None), "split70": (0.7, None), "pull_half": (0.6, 0.5),
            "pull_double": (0.6, 2.0)}


def score(rounds, zones):
    """The rows of the "Does it hold?" table in docs/METHOD.md, plus the fitted strengths."""
    _, pred = predictability.build(rounds, zones)
    _, tell = tells.build(rounds, zones)
    _, op = sniper.build(rounds, zones)
    _, side = one_side.build(rounds, zones)
    rows = {
        "tells": (tell["tested"], tell["promised"], tell["happened"]),
        "usual": (pred["usual_tested"], pred["usual_promised"], pred["usual_happened"]),
        "side": (side["tested"], side["promised"], side["happened"]),
        "headline": (side["headlines"]["tested"], side["headlines"]["promised"], side["headlines"]["happened"]),
        "holders": (op["holders"]["tested"], op["holders"]["promised"], op["holders"]["happened"]),
        "buys": (op["buys"]["tested"], op["buys"]["promised"], op["buys"]["happened"]),
    }
    alphas = {"usual": pred["usual_alpha"], "tells": tell["alpha"], "side": side["alpha"], "buys": op["buy_alpha"],
              "holders": op["holder_alpha"], "index": pred["alpha"]}
    return {k: {"tested": t, "promised": p, "happened": h} for k, (t, p, h) in rows.items()}, alphas


def force(alphas, factor):
    """Replace every fitted strength by `factor` times the one fitted with the app's settings."""
    predictability.fit_alpha = lambda splits: alphas["index"] * factor
    predictability.UsualSetups.fit_alpha = staticmethod(lambda tests: alphas["usual"] * factor)
    tells.fit_alpha = lambda cues: alphas["tells"] * factor
    one_side.fit_alpha = lambda claims: alphas["side"] * factor
    order = iter([alphas["buys"] * factor, alphas["holders"] * factor])
    sniper.fit = lambda tests: next(order)


def main():
    dataset = load_dataset(config.ROUNDS_DIR, config.DATA_DIR)
    zones = build_zones(dataset.rounds, json.loads(config.MAPS_JSON.read_text(encoding="utf-8")), dataset.floor,
                        dataset.map_matches)
    originals = (predictability.fit_alpha, predictability.UsualSetups.__dict__["fit_alpha"], tells.fit_alpha,
                 one_side.fit_alpha, sniper.fit)
    out, alphas = {}, None
    for name, (share, factor) in VARIANTS.items():
        predictability.split_by_match.__defaults__ = (share,)
        predictability.chronological.__defaults__ = (share,)
        if factor:
            force(alphas, factor)
        rows, fitted = score(dataset.rounds, zones)
        (predictability.fit_alpha, usual_fit, tells.fit_alpha, one_side.fit_alpha, sniper.fit) = originals
        predictability.UsualSetups.fit_alpha = usual_fit
        if name == "base":
            alphas = fitted
        gap = max(abs(r["promised"] - r["happened"]) for r in rows.values() if r["tested"])
        out[name] = {"rows": rows, "gap": round(gap, 3), "holds": gap <= GAP}
        print(f"{name:12} largest gap {gap:.3f} " + " ".join(
            f"{k}:{r['promised']}/{r['happened']}({r['tested']})" for k, r in rows.items()), flush=True)
    predictability.split_by_match.__defaults__ = (predictability.TRAIN_SHARE,)
    predictability.chronological.__defaults__ = (predictability.TRAIN_SHARE,)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
