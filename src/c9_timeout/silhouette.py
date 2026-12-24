"""Draw an original map silhouette from league-wide position occupancy, not map art."""

from __future__ import annotations

import io
import json
from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pandas as pd
from PIL import Image

from .geo import pack, to_uv
from .mapdata import MapInfo

SHAPE_SIZE = 256
SPECK_FRACTION = 0.005


def _disk_filter(mask: npt.NDArray[np.bool_], radius: int, dilate: bool) -> npt.NDArray[np.bool_]:
    """Use shifted Boolean max/min over a disk; the space outside the board is empty."""
    height, width = mask.shape
    padded = np.pad(mask, radius)
    out = np.full_like(mask, not dilate)
    combine = np.logical_or if dilate else np.logical_and
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx * dx + dy * dy <= radius * radius:
                y, x = radius + dy, radius + dx
                combine(out, padded[y:y + height, x:x + width], out=out)
    return out


def _components(region: npt.NDArray[np.bool_]) -> Iterator[tuple[list[tuple[int, int]], bool]]:
    """Yield 4-connected components of `region` (numpy-only flood fill) and whether they touch the border."""
    height, width = region.shape
    unseen = region.copy()
    for y, x in zip(*np.nonzero(unseen)):
        if not unseen[y, x]:
            continue
        unseen[y, x] = False
        stack = [(int(y), int(x))]
        cells: list[tuple[int, int]] = []
        border = False
        while stack:
            row, col = stack.pop()
            cells.append((row, col))
            if row in (0, height - 1) or col in (0, width - 1):
                border = True
            for r, c in ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)):
                if 0 <= r < height and 0 <= c < width and unseen[r, c]:
                    unseen[r, c] = False
                    stack.append((r, c))
        yield cells, border


def _set_cells(mask: npt.NDArray[np.bool_], cells: list[tuple[int, int]], value: bool) -> None:
    rows, cols = zip(*cells)
    mask[list(rows), list(cols)] = value


def _clean_specks(mask: npt.NDArray[np.bool_], fraction: float = SPECK_FRACTION) -> npt.NDArray[np.bool_]:
    """Drop isolated specks and fill small holes, both under a share of the walkable area.

    Sparse positions leave stray islands outside the map and pinholes inside it; a size relative to the
    map keeps real rooms and courtyards while removing the noise.
    """
    limit = max(1, int(fraction * int(mask.sum())))
    out = mask.copy()
    for cells, _ in _components(mask):
        if len(cells) < limit:
            _set_cells(out, cells, False)
    for cells, border in _components(~out):
        if not border and len(cells) < limit:
            _set_cells(out, cells, True)
    return out


def _smooth(mask: npt.NDArray[np.bool_]) -> npt.NDArray[np.bool_]:
    """Slight 3x3 box blur then threshold, so the outline is not jagged; frame and size are unchanged."""
    height, width = mask.shape
    padded = np.pad(mask.astype(np.float32), 1)
    total = sum(padded[dy:dy + height, dx:dx + width] for dy in range(3) for dx in range(3))
    return total / 9 >= 0.5


def build_shape(info: MapInfo, xs: Iterable[float], ys: Iterable[float],
                size: int = SHAPE_SIZE) -> npt.NDArray[np.uint8]:
    """Rasterize observed positions in the same frame as heat grids (rows=v, columns=u)."""
    u, v = to_uv(info, xs, ys)
    hist, _, _ = np.histogram2d(v, u, bins=size, range=[[0, 1], [0, 1]])
    radius = 3
    occupied = np.pad(hist > 0, radius)
    closed = _disk_filter(_disk_filter(occupied, radius, dilate=True), radius, dilate=False)
    cleaned = _clean_specks(closed[radius:-radius, radius:-radius])
    return _smooth(cleaned).astype(np.uint8) * 255


def build_all_shapes(rounds: pd.DataFrame, utility: pd.DataFrame, maps: dict[str, MapInfo]) -> dict[str, str]:
    """Combine both sides and all teams before rasterizing; retain no points or event counts."""
    if rounds.empty or not maps:
        return {}
    if not utility.empty and "map" not in utility:
        keys = ["series_id", "game_id"]
        utility = utility.merge(rounds[keys + ["map"]].drop_duplicates(), on=keys)
    shapes = {}
    for name, games in rounds.groupby("map"):
        if name not in maps:
            continue
        points = [games[["fk_x", "fk_y"]].to_numpy(), games[["plant_x", "plant_y"]].to_numpy()]
        if not utility.empty:
            points.append(utility.loc[utility["map"] == name, ["x", "y"]].to_numpy())
        xs, ys = np.concatenate(points).T
        blob = pack(build_shape(maps[name], xs, ys), size=SHAPE_SIZE)
        if blob is not None:
            shapes[name] = blob
    return shapes


def write_shapes(path: Path, shapes: dict[str, str]) -> None:
    """Write only packed silhouettes to the local cache."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(shapes), encoding="utf-8")


def shape_png(mask: npt.NDArray[np.uint8]) -> bytes:
    """Render a transparent map with a slate interior and a thin cyan edge."""
    walkable = mask > 0
    interior = _disk_filter(walkable, 2, dilate=False)
    rgba = np.zeros((*mask.shape, 4), dtype=np.uint8)
    rgba[interior] = (42, 51, 70, 255)
    rgba[walkable & ~interior] = (0, 174, 239, 153)
    buf = io.BytesIO()
    Image.fromarray(rgba).save(buf, format="PNG")
    return buf.getvalue()