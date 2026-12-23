"""Map callouts: turn raw (x, y) game positions into the names coaches use ("B Main", "A Site").

Callout points come from the public community API at valorant-api.com, which exposes the
in-game callout regions in the same centimetre coordinate frame that GRID uses. They are
downloaded once by build_cache.py and stored in the ignored cache folder.
"""

from __future__ import annotations

import json
import math
import urllib.request
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .config import CACHE_DIR, CALLOUTS_FILE, CALLOUTS_URL

IMAGE_DIR = CACHE_DIR / "map_images"
IMAGE_KINDS = ("display_icon", "splash", "list_icon")

SITE_LETTERS = ("A", "B", "C")


@dataclass(frozen=True)
class Callout:
    name: str          # "B Main"
    region: str        # "Main"
    super_region: str  # "B", "Mid", "Attacker Side", "Defender Side"
    x: float
    y: float


@dataclass(frozen=True)
class MapInfo:
    name: str
    callouts: tuple[Callout, ...]
    # Transform from game units to the in-game minimap frame (0..1), so plots have the
    # orientation players know: u = y * x_mul + x_add, v = x * y_mul + y_add.
    x_mul: float
    x_add: float
    y_mul: float
    y_add: float
    images: tuple[tuple[str, str], ...] = ()  # (kind, url): minimap, splash art, banner

    def to_minimap(self, x: float, y: float) -> tuple[float, float]:
        if not self.x_mul:
            return x, y
        return y * self.x_mul + self.x_add, x * self.y_mul + self.y_add


def download_callouts(path: Path = CALLOUTS_FILE) -> Path:
    req = urllib.request.Request(CALLOUTS_URL, headers={"User-Agent": "c9-timeout"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    maps = {}
    for m in payload.get("data", []):
        if not m.get("callouts"):
            continue
        maps[m["displayName"].lower()] = {
            "x_mul": m.get("xMultiplier") or 0,
            "x_add": m.get("xScalarToAdd") or 0,
            "y_mul": m.get("yMultiplier") or 0,
            "y_add": m.get("yScalarToAdd") or 0,
            "images": {"display_icon": m.get("displayIcon"), "splash": m.get("splash"),
                       "list_icon": m.get("listViewIcon")},
            "callouts": [
                {
                    "region": c["regionName"],
                    "super_region": c["superRegionName"],
                    "x": c["location"]["x"],
                    "y": c["location"]["y"],
                }
                for c in m["callouts"]
            ],
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(maps, indent=1), encoding="utf-8")
    return path


def _label(region: str, super_region: str) -> str:
    if super_region in SITE_LETTERS or super_region == "Mid":
        return f"{super_region} {region}"
    if super_region in ("Attacker Side", "Defender Side"):
        return f"{super_region.split()[0]} {region}"  # "Attacker Spawn"
    return region


@lru_cache(maxsize=4)
def load_maps(path: str = str(CALLOUTS_FILE)) -> dict[str, MapInfo]:
    p = Path(path)
    if not p.exists():
        return {}
    raw = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for name, m in raw.items():
        callouts = tuple(
            Callout(_label(c["region"], c["super_region"]), c["region"], c["super_region"], c["x"], c["y"])
            for c in m["callouts"]
        )
        images = tuple((k, v) for k, v in (m.get("images") or {}).items() if v)
        out[name] = MapInfo(name, callouts, m["x_mul"], m["x_add"], m["y_mul"], m["y_add"], images)
    return out


def nearest_callout(info: MapInfo | None, x: float | None, y: float | None) -> Callout | None:
    if info is None or x is None or y is None or not info.callouts:
        return None
    return min(info.callouts, key=lambda c: (c.x - x) ** 2 + (c.y - y) ** 2)


def zone_name(info: MapInfo | None, x: float | None, y: float | None) -> str:
    c = nearest_callout(info, x, y)
    return c.name if c else ""


def site_of(info: MapInfo | None, x: float | None, y: float | None) -> str:
    """Bomb site letter of a plant position: the super-region of the nearest site callout."""
    if info is None or x is None or y is None:
        return ""
    sites = [c for c in info.callouts if c.super_region in SITE_LETTERS]
    if not sites:
        return ""
    best = min(sites, key=lambda c: math.hypot(c.x - x, c.y - y))
    return best.super_region


def map_image(info: MapInfo | None, kind: str = "display_icon") -> bytes | None:
    """Map art from valorant-api.com, downloaded once into the ignored cache. None if offline."""
    if info is None:
        return None
    url = dict(info.images).get(kind)
    if not url:
        return None
    path = IMAGE_DIR / f"{info.name}-{kind}.png"
    if not path.exists():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "c9-timeout"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
        except Exception:
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return path.read_bytes()
