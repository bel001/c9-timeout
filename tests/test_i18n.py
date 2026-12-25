"""Every text exists in English and Spanish, and every read renders in both."""

import pandas as pd

from c9_timeout.analysis import Situation, build_reads, match_situation
from c9_timeout.i18n import READS, UI, read_text, t, val
from c9_timeout.ui import copy_link_button
from tests.test_core import _df


def test_every_ui_text_has_both_languages():
    for key, pair in UI.items():
        assert len(pair) == 2 and all(pair), key


def test_read_templates_have_both_languages():
    for key, langs in READS.items():
        assert {"en", "es"} <= set(langs), key


def test_reads_render_in_both_languages():
    m = match_situation(_df(), Situation("T", "test", "attacker"))
    reads = build_reads(m)
    assert reads
    for r in reads:
        en, es = r.text("en"), r.text("es")
        assert all(en) and all(es) and en != es


def test_values_and_format():
    assert val("es", "Full buy") == "Compra completa"
    assert val("en", "Full buy") == "Full buy"
    assert t("es", "chip_maps", n=3) == "3 mapas en el periodo"
    assert read_text("es", "op_yes", dict(holder="x", k=1, n=2, share="50%", base="10%", zone="", died=""))[2].endswith(".")


def test_trust_summary_names_the_top_repeating_read_types_in_both_languages():
    english = t("en", "trust_meaning")
    spanish = t("es", "trust_meaning")

    for meaning in (english, spanish):
        assert "52.9%" in meaning and "45.4%" in meaning and "42.0%" in meaning
        assert "Early tells" in meaning
    assert "opening utility" in english and "Operator" in english
    assert "utilidad inicial" in spanish and "Operator" in spanish


def test_utility_counter_depends_on_ability_role():
    base = dict(agent="Omen", ability="dark cover", zone="A Main", k=5, n=8, share="62%", base="20%", secs=40)
    smoke = read_text("en", "utility", base | {"ability_id": "dark-cover"})[2]
    recon = read_text("en", "utility", base | {"ability_id": "recon-bolt"})[2]
    assert "smoke" in smoke.lower() and "info" in recon.lower() and smoke != recon
    assert "humo" in read_text("es", "utility", base | {"ability_id": "dark-cover"})[2]


def test_copy_link_button_contains_the_shareable_filters():
    markup = copy_link_button({"mode": "self", "team": "c9gc", "map": "lotus", "side": "attacker",
                               "buy": "Full buy", "lang": "es"}, "Copy link", "Copied", "Failed")

    assert "mode=self&amp;team" not in markup
    assert "mode=self%26" not in markup
    assert "mode=self" in markup and "team=c9gc" in markup and "map=lotus" in markup
    assert "buy=Full+buy" in markup and "lang=es" in markup
    assert "navigator.clipboard.writeText" in markup
