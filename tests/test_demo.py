"""The hosted demo bundle loads and answers like the live source, with no event-level data."""

import gzip
import json

import pytest

from c9_timeout.analysis import Situation
from c9_timeout.source import BUNDLE_FILE, DemoSource
from c9_timeout.ui import default_sample_scenario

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


def test_default_scenario_is_cloud9_gc_lotus_attacking_full_buy():
    sample = {"mode": "self", "team_id": "c9gc", "map": "Lotus", "side": "attacker", "buy": "Full buy"}
    scenarios = [
        {**sample, "mode": "scout", "team_id": "opponent"},
        {**sample, "map": "Haven"},
        sample,
    ]

    assert default_sample_scenario(scenarios, {"c9gc": "Cloud9 GC"}) is sample
    assert default_sample_scenario(scenarios, {"c9gc": "Other team"}) is None


def test_demo_bundle_contains_the_curated_default_case():
    src = DemoSource()
    name_of = dict(zip(src.teams()["team_id"], src.teams()["name"]))

    scenario = default_sample_scenario(src.scenarios, name_of)

    assert scenario is not None
    assert scenario["map"].casefold() == "lotus"
    assert scenario["side"] == "attacker" and scenario["buy"] == "Full buy"


def test_demo_source_reads_stored_case_study_aggregates():
    cases = DemoSource().case_studies()

    assert len(cases) == 3
    assert cases[0]["team"] == "Cloud9 GC"
    assert cases[0]["early_tells"][0]["evaluation"]["status"] == "hit"
