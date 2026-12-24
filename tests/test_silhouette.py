"""Synthetic checks for map silhouettes and their shared rendering frame."""

import gzip
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from c9_timeout.geo import GRID, pack, unpack, zone_xy
from c9_timeout.mapdata import Callout, MapInfo
from c9_timeout.plots import board
from c9_timeout.silhouette import SHAPE_SIZE, build_all_shapes, build_shape, shape_png
from c9_timeout.source import DemoSource, LiveSource

INFO = MapInfo("test", (Callout("Mid Top", "Top", "Mid", 0.4, 0.3),), 1, 0, 1, 0)


def test_shape_closes_a_gap_in_the_square_in_the_minimap_frame() -> None:
    v, u = np.mgrid[40:100, 115:175]
    observed = ~((v >= 64) & (v <= 66))
    mask = build_shape(INFO, (v[observed] + 0.5) / 256, (u[observed] + 0.5) / 256)

    assert mask.shape == (256, 256) and mask.dtype == np.uint8
    assert np.all(mask[45:95, 120:170] == 255)
    assert not mask[:30].any() and not mask[:, :100].any()
    assert not mask[140, 65]


def test_shape_drops_specks_fills_small_holes_and_smooths() -> None:
    v, u = np.mgrid[40:120, 60:140]
    observed = ~((v >= 78) & (v <= 80) & (u >= 98) & (u <= 100))
    xs, ys = list(v[observed] + 0.5), list(u[observed] + 0.5)  # INFO maps game x to rows, y to columns
    xs += [200.5, 201.5, 200.5]
    ys += [200.5, 200.5, 201.5]
    mask = build_shape(INFO, np.array(xs) / 256, np.array(ys) / 256)

    assert not mask[190:215, 190:215].any()
    assert mask[78:81, 98:101].all()
    assert mask[50:110, 70:130].all()
    edge = mask[80, 55:65] > 0
    assert not edge[0] and edge[-1] and np.count_nonzero(np.diff(edge.astype(int))) == 1


@pytest.mark.parametrize("size", [GRID, SHAPE_SIZE])
def test_grid_pack_round_trip(size: int) -> None:
    mask = np.zeros((size, size), dtype=np.uint8)
    mask[10:24, 20:32] = 255
    args = {} if size == GRID else {"size": size}
    assert np.array_equal(unpack(pack(mask, **args), **args), mask)


def test_shape_png_and_board_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    mask = np.zeros((256, 256), dtype=np.uint8)
    mask[10:60, 10:60] = 255
    png = shape_png(mask)
    with Image.open(io.BytesIO(png)) as im:
        assert im.format == "PNG" and im.mode == "RGBA" and im.size == (256, 256)
        assert im.getpixel((0, 0)) == (0, 0, 0, 0)
        assert im.getpixel((30, 30)) == (42, 51, 70, 255)
        assert im.getpixel((10, 30)) == (0, 174, 239, 153)

    calls = []

    def missing_art(info: MapInfo) -> None:
        calls.append(info)

    monkeypatch.setattr("c9_timeout.plots.map_image", missing_art)
    default = board(INFO, labels=False, shape_png=png)
    assert not calls
    fallback = board(INFO, labels=False, art=True, shape_png=png)
    assert calls == [INFO]
    assert default.layout.images == fallback.layout.images
    image, = default.layout.images
    assert (image.x, image.y, image.sizex, image.sizey) == (0, 0, 1, 1)
    assert tuple(default.layout.yaxis.range) == (1, 0)
    assert tuple(default.data[0].text) == ("Mid Top",)


def test_shapes_use_the_whole_league_and_survive_both_sources(tmp_path: Path) -> None:
    rounds = pd.DataFrame({
        "series_id": ["s1"] * 2, "game_id": ["g1"] * 2, "team_id": ["A", "B"],
        "map": ["test"] * 2, "fk_x": [0.2, 0.4], "fk_y": [0.3, 0.5],
        "plant_x": [0.6, np.nan], "plant_y": [0.65, np.nan],
    })
    near = np.linspace(-0.02, 0.02, 9)
    ux, uy = np.meshgrid(0.7 + near, 0.8 + near)
    rounds = pd.concat([rounds.assign(**{c: rounds[c] for c in rounds}),
                        pd.DataFrame({"series_id": "s1", "game_id": "g1", "team_id": "A", "map": "test",
                                      "fk_x": np.repeat([0.2, 0.4], 81) + np.tile(ux.ravel() - 0.7, 2),
                                      "fk_y": np.repeat([0.3, 0.5], 81) + np.tile(uy.ravel() - 0.8, 2),
                                      "plant_x": np.tile(0.6 + ux.ravel() - 0.7, 2),
                                      "plant_y": np.tile(0.65 + uy.ravel() - 0.8, 2)})], ignore_index=True)
    utility = pd.DataFrame({"series_id": "s1", "game_id": "g1", "x": ux.ravel(), "y": uy.ravel(), "t": 90})
    maps = {"test": INFO}
    shapes = build_all_shapes(rounds, utility, maps)
    mask = unpack(shapes["test"], size=SHAPE_SIZE)
    assert mask is not None
    for x, y in [(0.2, 0.3), (0.4, 0.5), (0.6, 0.65), (0.7, 0.8)]:
        assert mask[int(x * SHAPE_SIZE), int(y * SHAPE_SIZE)] == 255

    path = tmp_path / "map_shapes.json"
    live = LiveSource(rounds, utility, maps, shape_path=path)
    assert live.map_shape("test") == shape_png(mask)
    assert json.loads(path.read_text(encoding="utf-8")) == shapes
    assert LiveSource(pd.DataFrame(), utility, {}, shape_path=path).map_shape("test") == shape_png(mask)

    bundle_path = tmp_path / "bundle.json.gz"
    with gzip.open(bundle_path, "wt", encoding="utf-8") as stream:
        json.dump({"shapes": shapes, "callout_labels": {"test": [["Mid Top", "Mid", 0.3, 0.4]]}}, stream)
    demo = DemoSource(bundle_path)
    assert demo.map_shape("test") == live.map_shape("test")
    assert demo.map_shape("missing") is None
    assert zone_xy(demo.map_info("test"), "Mid Top") == zone_xy(INFO, "Mid Top")