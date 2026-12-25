# Best AI-Powered Workflow Story: C9 TIMEOUT

The first version was built with Kiro before the JetBrains licenses arrived. PyCharm Pro, JetBrains Air and Junie
were used in the later phase. See the [workflow notes](docs/JETBRAINS_WORKFLOW.md).

## Screenshots

![Junie session on c9-timeout](docs/img/jetbrains-air-junie.png)

*Junie reports progress in JetBrains Air on cropping screenshots and checking them for private information.*

Look for subjects ending in `(built with Junie in JetBrains Air)` in the [commit history](https://github.com/bel001/c9-timeout/commits/main/). See also the [CI runs](https://github.com/bel001/c9-timeout/actions/workflows/tests.yml), [project settings](.idea/), [run configurations](.run/) and [Junie guidelines](.junie/).

## Tasks and acceptance checks

The review column describes the checks I asked for. It does not imply a separate manual review where the repository
doesn't record one.

| Goal | What Junie did | What I asked to check or clarify | Test evidence |
|---|---|---|---|
| Profile the Operator | Added the tab, holder shares, first-death outcomes, duel zones and live/demo answers. | Compare the same map, side, date window and buy; distinguish duel wins from round wins. | `tests/test_core.py` checks aggregates, filters and bundle loading. |
| Test GRID reversals | Built a compressed synthetic feed with three kept rounds and a rolled-back game. | A kill undone in round two must not be its first kill; never use downloaded data in this test. | `tests/test_parse.py` checks the first kill, buys, Op holder, plant site and final row count. |
| Measure retake carryover | Added a walk-forward retake result and exposed it on the card. | Flag site-specific weaknesses after at least five plants and a 12-point win-rate gap. | `tests/test_core.py` checks the losing-round comparison after a plant. |
| Summarize the map pool | Counted games by final round and added the sidebar and demo values. | Keep maps with fewer than three games visible and mark them as low data. | `tests/test_core.py` checks final-round results, the date filter and bundle values. |
| Compare weapon buys | Recorded primary weapons during parsing and aggregated weapon shares, double-sniper and shotgun rates. | Rebuild the cache after the parser schema changed, and compare with the league by buy type. | Parser and core tests check the stored loadout, buy rates and both sources. |
| Default to original maps | Built league-wide silhouettes and wired them into Tactical map, Replay, Opening utility and Operator. | Keep Riot imagery out of the app; preserve the plotting frame. | `tests/test_silhouette.py` checks occupancy, PNG pixels, alignment and live/demo loading. |
| Prepare the release | Applied inspection fixes, wrote the submission docs and added project rules for staging and building. | Don't change behavior in the inspection pass; match docs to the cache, check the staged paths and validate the demo. | `uv run pytest -q` and the demo smoke check cover the final release together. |

Release verification: `uv run pytest -q` passed all 31 tests, and the forced-demo smoke check rendered the six tabs
and Replay with the generated maps.

## What I learned

1. Turn a vague scouting request into counts, rates and denominators before asking for implementation.
2. Synthetic reversals make it possible to discuss a parser failure without sharing a licensed feed.
3. Keep historical tendencies separate from the next-match outcome that evaluates them.
4. Check what actually ships: a good local run is not a substitute for validating the bundle and starting the demo.

## Feedback on Junie and Air

### What worked well

- Junie carried multi-file features across analysis, both sources, the aggregate demo bundle, bilingual UI text and synthetic tests. The [Early tells change](https://github.com/bel001/c9-timeout/commit/ce0471e) and [recent-changes card](https://github.com/bel001/c9-timeout/commit/337a1b3) are concrete examples.
- The [hot-reload fix](https://github.com/bel001/c9-timeout/commit/aaac5de) addressed a cached `DemoSource` surviving module reload, and the [Python 3.12 CI fix](https://github.com/bel001/c9-timeout/commit/bd55f07) came from an actual failing workflow rather than a guessed compatibility issue.
- The current final check runs `uv run pytest -q` successfully with 54 tests, and the case-study report and demo bundle are both checked for aggregate-only output.

### What was hard

- Screen capture did not consistently show the desktop state described by the user. Some captures exposed old terminal scrollback, including a credential, so they were deleted; only the genuine Air screenshot that passed a privacy check was published.
- Streamlit kept a cached source instance after a code reload, making a class-based `isinstance` check unreliable until the source cache key and shared interface were fixed.
- Long workflows crossed many files and generated assets, so separating checked-in documentation and aggregate bundles from ignored video files and local credentials required explicit reviews of paths and staged content.

### Suggestions for the JetBrains team

1. Make screenshot capture report the active window and monitor, then show a preview that confirms it captured the expected IDE session before saving.
2. Offer a local, opt-in sensitive-text preflight for screenshots and terminal output that flags likely credentials without printing or uploading their values.
3. Add clearer Python hot-reload guidance or diagnostics for cached objects whose classes were reloaded, with a way to identify stale resources and invalidate them safely.