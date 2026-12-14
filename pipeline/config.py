"""Paths and constants shared by the pipeline."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("STL_DATA_DIR") or ROOT.parent / "stl-hackathon-2026-grid-starter")
DERIVED = ROOT / "derived"  # git-ignored: everything in it is built from licensed data
ROUNDS_DIR = DERIVED / "pipeline_rounds"
MAPS_JSON = DERIVED / "maps.json"
WEB_DIR = DERIVED / "web"  # aggregates only

THREE_SITE_MAPS = {"haven", "lotus"}
SNIPERS = {"operator", "outlaw", "marshal"}
PRIMARY = {"vandal", "phantom", "operator", "guardian", "bulldog", "odin", "ares", "outlaw", "marshal",
           "spectre", "stinger", "judge", "bucky"}
SNAP_TIMES = (10, 20, 30, 40)  # seconds after the buy phase ends

SETUP_END = 5  # casts up to 5 s after the buy phase count as the round's setup
EARLY_END = 20
PHASES = ("setup", "early", "mid", "post")  # post = after the plant

FLOOR_CM = 50  # cell size of the floor plan drawn from where players walked
BIN_CM = 300  # heatmap cell size
MIN_MATCHES_FOR_BINS = 3  # finer-than-zone output only when it mixes at least this many matches
