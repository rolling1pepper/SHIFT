"""Run the pipeline.

python -m pipeline extract   # event feeds -> derived/pipeline_rounds (several minutes)
python -m pipeline export    # rounds -> aggregate JSON in derived/web
python -m pipeline all
"""
import argparse
import json
from pathlib import Path

from . import config
from .dataset import load_dataset
from .export import export
from .extract import extract
from .zones import build_zones


def main():
    ap = argparse.ArgumentParser(prog="python -m pipeline", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("extract", "export", "all"))
    ap.add_argument("--data", type=Path, default=config.DATA_DIR)
    ap.add_argument("--rounds", type=Path, default=config.ROUNDS_DIR)
    ap.add_argument("--maps", type=Path, default=config.MAPS_JSON, help="from analysis/fetch_callouts.py")
    ap.add_argument("--out", type=Path, default=config.WEB_DIR)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--limit", type=int, default=0, help="only the first N series")
    a = ap.parse_args()
    if a.step in ("extract", "all"):
        print("extract", flush=True)
        extract(a.data, a.rounds, a.workers, a.limit, log=lambda s: print(s, flush=True))
    if a.step in ("export", "all"):
        print("export", flush=True)
        dataset = load_dataset(a.rounds, a.data)
        zones = build_zones(dataset.rounds, json.loads(a.maps.read_text(encoding="utf-8")), dataset.floor,
                            dataset.map_matches)
        export(dataset, zones, a.out)


if __name__ == "__main__":
    main()
