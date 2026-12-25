"""Both sources expose the same interface, so app.py never needs isinstance (it breaks on hot reload)."""

import pytest

from c9_timeout.source import SOURCE_VERSION, DemoSource, LiveSource

INTERFACE = ("demo", "map_info", "map_shape", "card", "layers", "utility_table", "matrix",
             "early_tells", "case_studies")


@pytest.mark.parametrize("cls", [DemoSource, LiveSource])
def test_sources_share_the_interface(cls: type) -> None:
    for name in INTERFACE:
        assert hasattr(cls, name), f"{cls.__name__} lacks {name}"


def test_demo_flag_tells_the_sources_apart() -> None:
    assert DemoSource.demo is True and LiveSource.demo is False
    assert SOURCE_VERSION
