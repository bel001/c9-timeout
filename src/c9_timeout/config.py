"""Paths and constants shared by the build script and the app."""

import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]

# The licensed GRID data lives in its own clone, next to this project, never inside it.
DATA_DIR = Path(os.environ.get("STL_DATA_DIR", PROJECT_DIR.parent / "stl-hackathon-2026-grid-starter"))

# Everything derived from the data goes here. The folder is git-ignored.
CACHE_DIR = Path(os.environ.get("C9_TIMEOUT_CACHE", PROJECT_DIR / "cache"))

ROUNDS_FILE = CACHE_DIR / "rounds.parquet"
UTILITY_FILE = CACHE_DIR / "utility.parquet"
CALLOUTS_FILE = CACHE_DIR / "map_callouts.json"
MAP_SHAPES_FILE = CACHE_DIR / "map_shapes.json"
BACKTEST_FILE = CACHE_DIR / "backtest.json"
BUILD_INFO_FILE = CACHE_DIR / "build_info.json"

CALLOUTS_URL = "https://valorant-api.com/v1/maps"

# Team loadout value (sum of the 5 players, read when the buy phase ends), in credits.
# Thresholds follow the usual broadcast/analytics buckets.
BUY_ECO_MAX = 5_000
BUY_SEMI_MAX = 10_000
BUY_FORCE_MAX = 20_000

BUY_ORDER = ["Pistol", "Eco", "Semi-eco", "Force", "Full buy"]
MOMENTUM_ORDER = ["After win", "After 2+ wins", "After loss", "After 2+ losses", "Half start"]
PRESSURE_ORDER = ["Normal", "Map point", "Overtime"]

# Only casts in this many seconds after the buy phase count as "opening utility".
OPENING_UTILITY_SECONDS = 40

CLOUD9_TEAM_NAMES = ("Cloud9", "Cloud9 GC")

RIOT_NOTICE = (
    "C9 TIMEOUT isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or a"
    "nyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc."
)
