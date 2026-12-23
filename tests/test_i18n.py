"""Every text exists in English and Spanish, and every read renders in both."""

import pandas as pd

from c9_timeout.analysis import Situation, build_reads, match_situation
from c9_timeout.i18n import READS, UI, read_text, t, val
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
