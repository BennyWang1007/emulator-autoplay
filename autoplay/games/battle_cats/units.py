"""Recognising which cat, in which form, is in each slot of the battle screen.

The icons, names and prices come from https://github.com/battlecatsinfo. They are packed into
assets/units.npz; after a game update, refresh it with

    git clone --depth 1 https://github.com/battlecatsinfo/img
    git clone --depth 1 https://github.com/battlecatsinfo/battlecatsinfo.github.io
    python -m autoplay.games.battle_cats.units img battlecatsinfo.github.io
"""
import argparse
import csv
import functools
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from cv2.typing import MatLike

from autoplay.core.geometry import Box
from autoplay.core.templates import read_image
from autoplay.games.battle_cats import ASSET_DIR

UNITS_FILE = ASSET_DIR / "units.npz"

# In battle an icon is enlarged and its lower part is covered by the price
ICON_SCALE = 1.41
VISIBLE_ICON = Box(3, 3, 147, 78, width_height=True)    # inside a slot
SLOT_CENTER = (75, 59)      # icons bounce around it
THUMBNAIL_SIZE = (49, 26)
MIN_SCORE = 0.85            # correct matches score above 0.95, other cats below 0.85
MIN_RETRY_SCORE = 0.92      # stricter for the retries, which have more chances to be wrong

BOUNCE_SCALES = (0.94, 1.1)     # undo the bounce of an icon that just became available or was tapped
# The part of a thumbnail that the 可召喚 label covers
UNLABELLED = np.ones(THUMBNAIL_SIZE[::-1], bool)
UNLABELLED[11:, 7:43] = False


@dataclass(frozen=True)
class Unit:
    id: int
    form: int           # 1 to 4
    name: str
    base_price: int     # in chapter 1; 0 if unknown. Later chapters cost 1.5 or 2 times as much
    score: float

    def __str__(self) -> str:
        return f"{self.name}（{self.form} 階）"


def _thumbnail(visible_icon: MatLike) -> np.ndarray:
    return cv2.resize(visible_icon, THUMBNAIL_SIZE, interpolation=cv2.INTER_AREA)


def _visible_thumbnail(slot: MatLike) -> MatLike:
    box = VISIBLE_ICON
    return _thumbnail(slot[box.y1:box.y2, box.x1:box.x2])


def _unlabelled(thumbnails: np.ndarray) -> np.ndarray:
    """In gray, since the cat is tinted while it has the label."""
    return thumbnails.mean(axis=-1)[:, UNLABELLED]


def _best_match(icons: np.ndarray, thumbnail: np.ndarray) -> tuple[int, float]:
    scores = icons @ _normalise(thumbnail)[0]
    best = int(scores.argmax())
    return best, float(scores[best])


def _normalise(thumbnails: np.ndarray) -> np.ndarray:
    """Flatten, and remove overall brightness and contrast: unaffordable cats are darkened."""
    vectors = thumbnails.reshape(len(thumbnails), -1).astype(np.float32)
    vectors -= vectors.mean(axis=1, keepdims=True)
    return vectors / (np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-6)


class UnitCatalog:
    def __init__(self, path: Path = UNITS_FILE) -> None:
        with np.load(path) as data:
            self.ids, self.forms = data["ids"], data["forms"]
            self.names, self.prices = data["names"], data["prices"]
            thumbnails = data["thumbnails"]
        self._icons = _normalise(thumbnails)
        self._blue_icons = _normalise(thumbnails[..., 0])
        self._unlabelled_icons = _normalise(_unlabelled(thumbnails))

    def identify(self, slot: MatLike) -> Unit | None:
        """The cat in a slot, or None when the slot is empty or something covers it."""
        icon = _visible_thumbnail(slot)
        best, score = _best_match(self._icons, icon[None])
        if score < MIN_SCORE:
            best, score = max(self._retries(slot, icon), key=lambda match: match[1])
            if score < MIN_RETRY_SCORE:
                return None
        return Unit(int(self.ids[best]), int(self.forms[best]), str(self.names[best]),
                    int(self.prices[best]), score)

    def _retries(self, slot: MatLike, icon: MatLike) -> Iterator[tuple[int, float]]:
        # A yellow flash hardly changes the blue channel
        yield _best_match(self._blue_icons, icon[None, ..., 0])
        yield _best_match(self._unlabelled_icons, _unlabelled(icon[None]))
        height, width = slot.shape[:2]
        for scale in BOUNCE_SCALES:
            matrix = cv2.getRotationMatrix2D(SLOT_CENTER, 0, scale)
            yield _best_match(self._icons, _visible_thumbnail(cv2.warpAffine(slot, matrix, (width, height)))[None])


@functools.cache
def load_catalog() -> UnitCatalog:
    return UnitCatalog()


# ---- Building units.npz ----
def _read_icon(path: Path) -> MatLike:
    icon = read_image(path, cv2.IMREAD_UNCHANGED)
    if icon.shape[2] == 4:      # on white, like the game shows it
        alpha = icon[..., 3:] / 255
        icon = (icon[..., :3] * alpha + 255 * (1 - alpha)).astype(np.uint8)
    icon = cv2.resize(icon, None, fx=ICON_SCALE, fy=ICON_SCALE)
    return icon[:VISIBLE_ICON.height, :VISIBLE_ICON.width]


def build(image_repo: Path, data_repo: Path, output: Path = UNITS_FILE) -> int:
    stats: dict[int, list[tuple[str, int]]] = {}
    with (data_repo / "data/catstat.tsv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            stats.setdefault(int(row["id"]), []).append((row["name_tw"] or row["name_jp"], int(row["price"])))

    units = []
    for path in (image_repo / "u").glob("*/*.png"):
        if not re.fullmatch(r"\d", path.stem):
            continue
        unit_id, form = int(path.parent.name), int(path.stem)
        forms = stats.get(unit_id, [])
        name, price = forms[form] if form < len(forms) else (f"#{unit_id}", 0)
        units.append((unit_id, form + 1, name, price, _thumbnail(_read_icon(path))))
    units.sort(key=lambda unit: unit[:2])
    ids, forms, names, prices, thumbnails = zip(*units)
    np.savez_compressed(output, ids=np.array(ids, np.int16), forms=np.array(forms, np.int8), names=np.array(names),
                        prices=np.array(prices, np.int32), thumbnails=np.stack(thumbnails))
    return len(units)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rebuild units.npz from the battlecatsinfo repositories.")
    parser.add_argument("img", type=Path)
    parser.add_argument("site", type=Path)
    args = parser.parse_args()
    print(f"Saved {build(args.img, args.site)} units to {UNITS_FILE}")
