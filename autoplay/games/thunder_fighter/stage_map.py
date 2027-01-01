"""Where the stages are: on the map, which can be scrolled, and which one an open window belongs to.

A stage is not recognized by its own picture: every fourth one is a boss without a number, and the faces of friends
cover some of the others. But all of them keep their places on the map, and the three stars below them look the
same, so the stars that are on the screen tell how far the map is scrolled, and with that where every stage is.
"""
import tomllib

import cv2
import numpy as np
from cv2.typing import MatLike

from autoplay.core.templates import read_image
from autoplay.games.thunder_fighter import ASSET_DIR

STAGE_DIR = ASSET_DIR / "stages"

STARS_SCORE = 0.75
MIN_STARS = 2               # rows of stars that must agree on how far the map is scrolled
MAP_TOP, MAP_BOTTOM = 240, 1450     # the part of the screen that shows the map
TOLERANCE = 5

# Left end of the title, and its top in the window of a stage and in the higher one of a boss
TITLE_X = 118
TITLE_TOPS = {"start": 532, "start_boss": 394}
TITLE_SIZE = (312, 36)
TITLE_PAD = 6
TITLE_SCORE = 0.9


def load_positions() -> dict[int, tuple[int, int]]:
    """Of the stars of each stage: x on the screen, and how high they are on the map."""
    with (STAGE_DIR / "stages.toml").open("rb") as file:
        return {int(stage): (x, height) for stage, (x, height) in tomllib.load(file)["stages"].items()}


def find_stars(gray: MatLike, stars: MatLike, scale: float) -> list[tuple[int, int]]:
    """The centers of all rows of three stars, in pixels of the full-size screenshot."""
    scores = cv2.matchTemplate(gray, stars, cv2.TM_CCOEFF_NORMED)
    height, width = stars.shape[:2]
    found: list[tuple[int, int]] = []
    while True:
        _, score, _, (x, y) = cv2.minMaxLoc(scores)
        if score < STARS_SCORE:
            return found
        center = round((x + width / 2) / scale), round((y + height / 2) / scale)
        if MAP_TOP < center[1] < MAP_BOTTOM:
            found.append(center)
        scores[max(0, y - height // 2):y + height // 2 + 1, max(0, x - width // 2):x + width // 2 + 1] = 0


def find_scroll(found: list[tuple[int, int]], positions: dict[int, tuple[int, int]]) -> int | None:
    """What to subtract the height of a stage from to get its y on the screen; None when it is not clear."""
    def count(scroll: int) -> int:
        return sum(any(abs(x - stage_x) <= TOLERANCE and abs(scroll - height - y) <= TOLERANCE
                       for stage_x, height in positions.values()) for x, y in found)

    votes = {y + height: count(y + height) for x, y in found
             for stage_x, height in positions.values() if abs(x - stage_x) <= TOLERANCE}
    if not votes:
        return None
    best = max(votes, key=votes.__getitem__)
    rival = max((n for scroll, n in votes.items() if abs(scroll - best) > 2 * TOLERANCE), default=0)
    # Among stages that are not known yet, two may match by chance
    enough = votes[best] >= max(MIN_STARS, len(found) / 2)
    return best if enough and votes[best] > rival else None


class Titles:
    """Reads which stage a window belongs to, by comparing its title with those of all stages."""

    def __init__(self) -> None:
        self.images = {stage: cv2.cvtColor(read_image(STAGE_DIR / f"title_{stage:02d}.png"), cv2.COLOR_BGR2GRAY)
                       for stage in load_positions()}

    def scores(self, screen: MatLike, top: int) -> dict[int, float]:
        width, height = TITLE_SIZE
        area = screen[top - TITLE_PAD:top + height + TITLE_PAD, TITLE_X - TITLE_PAD:TITLE_X + width + TITLE_PAD]
        gray = cv2.cvtColor(area, cv2.COLOR_BGR2GRAY)
        return {stage: float(np.max(cv2.matchTemplate(gray, image, cv2.TM_CCOEFF_NORMED)))
                for stage, image in self.images.items()}

    def read(self, screen: MatLike, top: int) -> int | None:
        scores = self.scores(screen, top)
        best = max(scores, key=scores.__getitem__)
        return best if scores[best] > TITLE_SCORE else None
