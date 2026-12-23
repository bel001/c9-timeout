"""The hosted demo bundle loads and answers like the live source, with no event-level data."""

import gzip
import json

import pytest

from c9_timeout.analysis import Situation
from c9_timeout.source import BUNDLE_FILE, DemoSource

pytestmark = pytest.mark.skipif(not BUNDLE_FILE.exists(), reason="demo bundle not built")


def test_bundle_has_no_event_level_fields():
    from build_demo import check_bundle

    with gzip.open(BUNDLE_FILE, "rt", encoding="utf-8") as f:
        check_bundle(json.load(f))


def test_demo_answers_every_scenario():
    src = DemoSource()
    assert len(src.teams()) >= 10 and src.scenarios
    for sc in src.scenarios:
        s = Situation(sc["team_id"], sc["map"], sc["side"], buy=sc["buy"])
        card = src.card(s)
        assert card["tp"]["n"] > 0 and len(card["reads"]) >= 3
        lay = src.layers(card["situation"])
        assert lay["heat"]["duel"] is not None and lay["points"] is None
        assert not src.utility_table(sc["team_id"], sc["map"], sc["side"], "").empty
