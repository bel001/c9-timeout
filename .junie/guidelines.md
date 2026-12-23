# Project rules (C9 TIMEOUT, Cloud9 x JetBrains hackathon, Category 1)

- NEVER commit GRID data or anything derived at event level: no `*.zst`, `*.jsonl`, `*.parquet`, `*.csv`, nothing under `cache/` or `../stl-hackathon-2026-grid-starter`. Before every commit run `git diff --cached --name-only` and abort if any of those appear.
- `demo/bundle.json.gz` is allowed: aggregates only. `build_demo.py`'s `check_bundle` must pass.
- Every user-facing text goes in `src/c9_timeout/i18n.py` in English AND Spanish.
- New features must work in both data sources in `src/c9_timeout/source.py` (`LiveSource` and `DemoSource`). If a feature adds data the demo needs, add it to `build_demo.py`.
- Tests use synthetic data only (`tests/`). Run `uv run pytest -q` before committing; all must pass.
- Keep the existing style: type hints, small functions, docstrings that explain why.
- Commit with a clear message ending in `(built with Junie in JetBrains Air)` and push to `origin main`.
- Never touch licenses, accounts or secrets.