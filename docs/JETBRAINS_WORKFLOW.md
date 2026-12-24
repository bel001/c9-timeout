# JetBrains tools and AI workflow

## How the project was built

- **Before the JetBrains licenses arrived:** The first version was built with Kiro. The initial Git history
  contains the GRID parser, walk-forward backtest and Streamlit app before the Junie-marked work.
- **JetBrains phase:** PyCharm Pro provided project settings in `.idea/`, shared launch configurations in `.run/`,
  and Python inspections. I gave Junie repository tasks in JetBrains Air, with rules in `.junie/guidelines.md`.

## Tools used

| Tool | What for |
|---|---|
| PyCharm Pro | `TIMEOUT app` launches Streamlit; `Build cache` runs `build_cache.py`. The Python inspection pass checked source and entry points. |
| JetBrains Air | Provided the workspace for the requests and follow-up requirements. |
| Junie | Edited the app, source adapters, demo builder, tests and docs. The feature and verification notes are in [AI Showcase](../AI_SHOWCASE.md). |

To reproduce the validation, select the project's `uv` virtual environment as the PyCharm interpreter and run
`uv run pytest -q`. To identify the Junie phase in the history, look for commit subjects ending in
`(built with Junie in JetBrains Air)`.

## Screenshots

![Junie session on c9-timeout](img/jetbrains-air-junie.png)

*Junie reports progress in JetBrains Air on cropping screenshots and checking them for private information.*

Find the marked subjects in the [commit history](https://github.com/bel001/c9-timeout/commits/main/), check the [CI runs](https://github.com/bel001/c9-timeout/actions/workflows/tests.yml) and inspect the shared [`.idea`](../.idea/), [`.run`](../.run/) and [`.junie`](../.junie/) folders.

## What I learned

1. Name the denominator in the task; a share of Op rounds is not a share of players.
2. Put reversals into a small regression feed. A final row count alone doesn't tell you which kill survived.
3. A demo needs its own acceptance check. Passing live-source tests doesn't prove the demo contains the aggregates.
4. Write the publication boundary down: keep licensed rows local, inspect staged paths, and validate the bundle before shipping it.
