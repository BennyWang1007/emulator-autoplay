"""Reading the candies on the board and finding swaps that match."""
from collections.abc import Iterator
from functools import cache

import cv2
import numpy as np
from cv2.typing import MatLike

from autoplay.core.templates import read_image
from autoplay.games.candy_crush import ASSET_DIR

Point = tuple[int, int]     # x, y on the screen
Cell = tuple[int, int]      # row, column on the board

# From one candy to the next
CELL_WIDTH, CELL_HEIGHT = 96, 104
# Matches closer than this are the same candy
SAME_CANDY = 40

COLORS = ("red", "green", "blue", "orange", "purple", "yellow")
KIND_SYMBOLS = {"normal": " ", "enhanced": "*", "enhanced2": "*", "fish": "~", "wrapped": "#", "mysterious": "?", "key": "K"}


@cache
def candy_images() -> dict[str, MatLike]:
    """Images with transparency, named like "normal_red" or "special_wildcard"."""
    images = {}
    for path in sorted((ASSET_DIR / "candy").glob("*.png")):
        kind, color, *_ = path.stem.split("_")      # normal_red_masked_88x88
        images[f"{kind}_{color}"] = read_image(path, cv2.IMREAD_UNCHANGED)
    return images


def color_of(candy: str) -> str:
    return candy.partition("_")[2]


def find_candies(screen: MatLike, use_mask: bool = False, threshold: float = 0.8) -> list[tuple[str, Point]]:
    """Every candy with the position of its centre. With use_mask, what is behind a candy is ignored."""
    gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
    found: list[tuple[float, str, Point]] = []
    for candy, image in candy_images().items():
        if use_mask:
            scores = cv2.matchTemplate(screen, image[:, :, :3], cv2.TM_CCOEFF_NORMED, mask=image[:, :, 3])
        else:
            scores = cv2.matchTemplate(gray, cv2.cvtColor(image[:, :, :3], cv2.COLOR_BGR2GRAY), cv2.TM_CCOEFF_NORMED)
        height, width = image.shape[:2]
        # A masked score is infinite or not a number where the screen is a single colour
        ys, xs = np.where(np.isfinite(scores) & (scores >= threshold))
        found += [(float(scores[y, x]), candy, (int(x) + width // 2, int(y) + height // 2)) for x, y in zip(xs, ys)]

    # Several images may match one candy, such as the plain and the striped one: the best score is right
    candies: list[tuple[str, Point]] = []
    for _, candy, (x, y) in sorted(found, reverse=True):
        if all((x - x2) ** 2 + (y - y2) ** 2 >= SAME_CANDY ** 2 for _, (x2, y2) in candies):
            candies.append((candy, (x, y)))
    return candies


def to_grid(candies: list[tuple[str, Point]]) -> tuple[dict[Cell, str], dict[Cell, Point]]:
    """The candy in each cell, and where it is on the screen. The top left candies are row 0 and column 0."""
    if not candies:
        return {}, {}
    left = min(x for _, (x, _) in candies)
    top = min(y for _, (_, y) in candies)
    cells, positions = {}, {}
    for candy, (x, y) in candies:
        cell = round((y - top) / CELL_HEIGHT), round((x - left) / CELL_WIDTH)
        cells[cell] = candy
        positions[cell] = (x, y)
    return cells, positions


def possible_moves(cells: dict[Cell, str]) -> Iterator[tuple[Cell, Cell]]:
    """Swaps of two neighbours that match, from the top left to the bottom right."""
    for row, column in sorted(cells):
        for other in ((row, column + 1), (row + 1, column)):
            if other in cells and _is_match(cells, (row, column), other):
                yield (row, column), other


def _is_match(cells: dict[Cell, str], a: Cell, b: Cell) -> bool:
    candies = cells[a], cells[b]
    if any("wildcard" in candy for candy in candies) or all(candy.startswith("enhanced") for candy in candies):
        return True
    swapped = {**cells, a: cells[b], b: cells[a]}
    return _lines_up(swapped, a) or _lines_up(swapped, b)


def _lines_up(cells: dict[Cell, str], cell: Cell) -> bool:
    """Whether the candy is part of a row or column of three."""
    color = color_of(cells[cell])
    for down, right in ((0, 1), (1, 0)):
        count = 1
        for direction in (1, -1):
            row, column = cell
            while True:
                row, column = row + direction * down, column + direction * right
                if (row, column) not in cells or color_of(cells[row, column]) != color:
                    break
                count += 1
        if count >= 3:
            return True
    return False


def find_move(screen: MatLike, threshold: float = 0.8) -> tuple[Point, Point] | None:
    """Two positions on the screen to swap, or None if no match is seen."""
    for use_mask in (False, True):      # the mask finds more candies, but is slower and less certain
        cells, positions = to_grid(find_candies(screen, use_mask, threshold))
        for a, b in possible_moves(cells):
            return positions[a], positions[b]
    return None


def format_board(cells: dict[Cell, str]) -> str:
    """The board as text: a letter for the colour, then * striped, # wrapped, ~ fish, ? mystery, K key."""
    if not cells:
        return "(no candies)"
    rows = range(max(row for row, _ in cells) + 1)
    columns = range(max(column for _, column in cells) + 1)

    def symbol(candy: str | None) -> str:
        if candy is None:
            return ". "
        kind, _, color = candy.partition("_")
        return color[0].upper() + KIND_SYMBOLS.get(kind, "?") if color in COLORS else "??"

    lines = ["   " + " ".join(f"{column:2}" for column in columns)]
    lines += [f"{row:2} " + " ".join(symbol(cells.get((row, column))) for column in columns) for row in rows]
    return "\n".join(lines)
