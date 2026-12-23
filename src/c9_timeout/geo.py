"""Map geometry shared by the live app and the demo bundle.

Heat layers are stored as blurred, normalised density grids in the minimap frame (0..1). The blur
and the 1..255 quantisation mean a grid is an aggregate: it shows where things happen often and
can't be turned back into individual events.
"""

from __future__ import annotations

import base64
import zlib

import numpy as np

from .mapdata import MapInfo

GRID = 96
SIGMA = 2.0
FLOOR = 0.07


def to_uv(info: MapInfo | None, xs, ys) -> tuple[np.ndarray, np.ndarray]:
    xs, ys = np.asarray(list(xs), float), np.asarray(list(ys), float)
    if info is None or not info.x_mul:
        return xs, ys
    return ys * info.x_mul + info.x_add, xs * info.y_mul + info.y_add


def _blur(grid: np.ndarray, sigma: float) -> np.ndarray:
    r = int(3 * sigma) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    grid = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 0, grid)
    return np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 1, grid)


def heat_grid(info: MapInfo | None, xs, ys, min_points: int = 3) -> np.ndarray | None:
    """uint8 grid (rows = v, cols = u), 0 = transparent."""
    u, v = to_uv(info, xs, ys)
    if len(u) < min_points or info is None or not info.x_mul:
        return None
    h, _, _ = np.histogram2d(v, u, bins=GRID, range=[[0, 1], [0, 1]])
    z = _blur(h, SIGMA)
    if z.max() <= 0:
        return None
    z = z / z.max()
    out = np.where(z < FLOOR, 0, np.clip(np.round(z * 255), 1, 255)).astype(np.uint8)
    return out


def pack(grid: np.ndarray | None, size: int = GRID) -> str | None:
    if grid is None:
        return None
    if grid.shape != (size, size):
        raise ValueError(f"Expected a {size}×{size} grid")
    return base64.b64encode(zlib.compress(grid.tobytes(), 9)).decode()


def unpack(blob: str | None, size: int = GRID) -> np.ndarray | None:
    if not blob:
        return None
    return np.frombuffer(zlib.decompress(base64.b64decode(blob)), dtype=np.uint8).reshape(size, size)


def zone_xy(info: MapInfo | None, zone: str) -> tuple[float, float] | None:
    """Minimap position of a callout by its display name ("B Main")."""
    if info is None:
        return None
    for c in info.callouts:
        if c.name == zone:
            u, v = info.to_minimap(c.x, c.y)
            return float(u), float(v)
    return None
