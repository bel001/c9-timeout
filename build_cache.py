"""Build the local cache that the app reads.

    uv run python build_cache.py               # all VALORANT series
    uv run python build_cache.py --limit 20    # quick smoke build
    uv run python build_cache.py --cloud9      # only Cloud9 / Cloud9 GC series and their events

Reads the GRID data from STL_DATA_DIR (default: ../stl-hackathon-2026-grid-starter) and
writes everything to ./cache, which is git-ignored. Nothing here is uploaded anywhere.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed

import pandas as pd

from c9_timeout.config import (
    BUILD_INFO_FILE, CACHE_DIR, CALLOUTS_FILE, CLOUD9_TEAM_NAMES, DATA_DIR, MAP_SHAPES_FILE, ROUNDS_FILE, UTILITY_FILE,
)
from c9_timeout.mapdata import download_callouts, load_maps
from c9_timeout.parse import parse_series
from c9_timeout.silhouette import build_all_shapes, write_shapes


def _load_series_index() -> list[dict]:
    index = DATA_DIR / "val" / "series.csv"
    if not index.exists():
        sys.exit(
            f"GRID data not found at {DATA_DIR}.\n"
            "Clone it next to this project:\n"
            "  git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git ../stl-hackathon-2026-grid-starter\n"
            "or set STL_DATA_DIR to its location."
        )
    with index.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _invalid_series() -> set[str]:
    games = DATA_DIR / "meta" / "games.csv"
    bad = set()
    with games.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["title"] == "val" and row["session_valid"] != "True":
                bad.add(row["series_id"])
    return bad


def _work(row: dict) -> tuple[str, list, list, Counter, str]:
    maps = load_maps(str(CALLOUTS_FILE))
    feed = DATA_DIR / row["file"]
    supp = DATA_DIR / row["ability_supplement"] if row.get("ability_supplement") else None
    try:
        res = parse_series(
            row["series_id"], feed, supp, maps,
            meta={"event": row["event"], "date": row["scheduled_start"][:10]},
        )
        return row["series_id"], res.rounds, res.utility, res.stats, ""
    except Exception as exc:  # keep going; report at the end
        return row["series_id"], [], [], Counter(), f"{type(exc).__name__}: {exc}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=0, help="process only the first N series (smoke test)")
    ap.add_argument("--cloud9", action="store_true", help="only events where Cloud9 or Cloud9 GC played")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--skip-backtest", action="store_true")
    args = ap.parse_args()

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if not CALLOUTS_FILE.exists():
        print("Downloading map callouts from valorant-api.com ...")
        try:
            download_callouts()
        except Exception as exc:
            print(f"  could not download callouts ({exc}); zones and sites will be empty")

    series = _load_series_index()
    invalid = _invalid_series()
    series = [s for s in series if s["series_id"] not in invalid]
    if args.cloud9:
        c9_events = {s["event"] for s in series if any(n in s["teams"] for n in CLOUD9_TEAM_NAMES)}
        series = [s for s in series if s["event"] in c9_events]
    if args.limit:
        series = series[: args.limit]
    print(f"Processing {len(series)} series with {args.workers} workers (skipped {len(invalid)} invalid)")

    t0 = time.time()
    rounds, utility, stats, errors = [], [], Counter(), {}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(_work, s) for s in series]
        for i, fut in enumerate(as_completed(futures), 1):
            sid, r, u, st, err = fut.result()
            rounds.extend(r)
            utility.extend(u)
            stats.update(st)
            if err:
                errors[sid] = err
            if i % 50 == 0 or i == len(series):
                print(f"  {i}/{len(series)} series, {len(rounds):,} team-rounds, {time.time() - t0:.0f}s")

    df = pd.DataFrame(rounds)
    ut = pd.DataFrame(utility)
    df.to_parquet(ROUNDS_FILE, index=False)
    ut.to_parquet(UTILITY_FILE, index=False)
    write_shapes(MAP_SHAPES_FILE, build_all_shapes(df, ut, load_maps(str(CALLOUTS_FILE))))
    info = {
        "series": len(series),
        "series_with_rounds": int(df["series_id"].nunique()) if len(df) else 0,
        "team_rounds": len(df),
        "utility_casts": len(ut),
        "teams": int(df["team_id"].nunique()) if len(df) else 0,
        "errors": errors,
        "stats": dict(stats),
        "seconds": round(time.time() - t0, 1),
    }
    BUILD_INFO_FILE.write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in info.items() if k != "stats"}, indent=2))

    if not args.skip_backtest and len(df):
        from c9_timeout.backtest import run_backtest

        print("Running backtest (about 2 minutes) ...")
        summary = run_backtest(df, ut)
        print(json.dumps(summary["carryover"], indent=2))
        print(json.dumps(summary["predictors"], indent=2))


if __name__ == "__main__":
    main()
