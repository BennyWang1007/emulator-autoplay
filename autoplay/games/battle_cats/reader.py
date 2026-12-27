"""Reading the numbers on the battle screen: the money, and the price of each cat."""
from dataclasses import dataclass

import cv2
import numpy as np
from cv2.typing import MatLike

from autoplay.core.geometry import Box
from autoplay.core.templates import read_image
from autoplay.games.battle_cats import ASSET_DIR

# The ten cats, in two rows of five
SLOTS = [Box(350 + 730 * column // 4, 632 + 134 * row, 160, 122, width_height=True)
         for row in range(2) for column in range(5)]


def crop(image: MatLike, box: Box) -> MatLike:
    return image[box.y1:box.y2, box.x1:box.x2]


# ---- Money: "915/16500" at the top right ----
MONEY_AREA = Box(1106, 22, 446, 46, width_height=True)
MONEY_CELL_WIDTH = 41       # the characters are evenly spaced and right-aligned
MONEY_THRESHOLD = 0.7
MONEY_MIN_HEIGHT = 30


def _load_money_digits() -> dict[str, MatLike]:
    digits = {}
    for digit in "0123456789":
        image = read_image(ASSET_DIR / "budget_digits" / f"{digit}.png", cv2.IMREAD_GRAYSCALE)
        # Slightly lower than a cell, so a digit may be a pixel or two off
        _, digits[digit] = cv2.threshold(image[2:-2], 127, 255, cv2.THRESH_BINARY)
    return digits


MONEY_DIGITS = _load_money_digits()


def read_money(screen: MatLike) -> tuple[int, int] | None:
    """(money, maximum), or None if they are not on the screen."""
    hsv = cv2.cvtColor(crop(screen, MONEY_AREA), cv2.COLOR_BGR2HSV)
    yellow = cv2.inRange(hsv, np.array([20, 100, 100]), np.array([30, 255, 255]))

    # From the right: the maximum, one cell with the slash, then the money
    numbers = ["", ""]
    part = 0
    for right in range(yellow.shape[1], 0, -MONEY_CELL_WIDTH):
        cell = yellow[:, max(0, right - MONEY_CELL_WIDTH):right]
        digit = _match_money_digit(cell)
        if digit:
            numbers[part] = digit + numbers[part]
        elif part == 0 and numbers[0]:
            part = 1
        else:
            break
    maximum, money = numbers
    return (int(money), int(maximum)) if money and maximum else None


def _match_money_digit(cell: MatLike) -> str:
    cell = _remove_background(cell)
    best, best_score = "", MONEY_THRESHOLD
    for digit, template in MONEY_DIGITS.items():
        if template.shape[1] > cell.shape[1]:
            continue
        score = float(cv2.matchTemplate(cell, template, cv2.TM_CCOEFF_NORMED).max())
        if score > best_score:
            best, best_score = digit, score
    return best


def _remove_background(cell: MatLike) -> MatLike:
    """Keep only shapes that can be a digit. Digits have a black outline, so they never touch the
    sides of their cell, while yellowish scenery behind them does or is broken into small pieces."""
    _, labels, stats, _ = cv2.connectedComponentsWithStats(cell)
    left, width, height = stats[:, cv2.CC_STAT_LEFT], stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT]
    keep = (left > 0) & (left + width < cell.shape[1]) & (height >= MONEY_MIN_HEIGHT)
    return np.where(keep[labels], cell, 0).astype(np.uint8)


# ---- Prices: seven-segment digits at the bottom of each cat ----
PRICE_AREA = Box(40, 86, 92, 36, width_height=True)     # inside a slot
DIGIT_WIDTH, DIGIT_HEIGHT, DIGIT_SPACING = 15, 27, 21
FIRST_DIGIT = (8, 5)        # x, y inside the price area

# Boxes inside a digit: the seven segments, then the two centre strokes only a 1 has
SEGMENTS = [
    Box(4, 1, 11, 4),                           # top
    Box(1, 5, 3, 12), Box(12, 5, 14, 12),       # upper left, upper right
    Box(4, 13, 11, 15),                         # middle
    Box(1, 16, 3, 23), Box(12, 16, 14, 23),     # lower left, lower right
    Box(4, 24, 11, 26),                         # bottom
    Box(6, 5, 9, 12), Box(6, 16, 9, 23),
]
LIT_SEGMENTS = np.array([[int(lit) for lit in row] for row in (
    "111011100", "000000011", "101110100", "101101100", "011101000",
    "110101100", "110111100", "111001000", "111111100", "111101100",
)], dtype=float)
# The parts a digit leaves empty are black, unlike the artwork: inside the loops, or beside a 1
EMPTY = [Box(5, 6, 10, 11), Box(5, 17, 10, 22)]
EMPTY_BESIDE_1 = [Box(1, 5, 4, 23), Box(11, 5, 14, 23)]
MAX_EMPTY_LIGHT = 0.45      # compared with the brightness of the digit
MIN_BRIGHTNESS = 60
MAX_SEGMENT_ERROR = 0.08    # correct digits stay below 0.06, artwork is almost always above 0.2


def _yellowness(image: MatLike) -> MatLike:
    """Bright where the image is yellow. White artwork behind the digits turns black."""
    b, g, r = cv2.split(image.astype(np.int16))
    return np.clip(np.minimum(g, r) - b, 0, 255).astype(np.uint8)


def read_price(slot: MatLike) -> int | None:
    """The price shown on a slot, or None if there is none."""
    area = cv2.copyMakeBorder(crop(slot, PRICE_AREA), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    # Integral images, to average over any box in constant time
    yellow = cv2.integral(_yellowness(area))
    light = cv2.integral(area.max(axis=2))
    text = ""
    for index in reversed(range(4)):
        digit = _read_segments(yellow, light, FIRST_DIGIT[0] + index * DIGIT_SPACING, FIRST_DIGIT[1])
        if digit is None:
            break
        text = str(digit) + text
    return int(text) if text else None


def _mean(sums: MatLike, box: Box, x: int, y: int) -> float:
    """Average inside the box, moved by (x, y)."""
    x1, y1, x2, y2 = x + box.x1, y + box.y1, x + box.x2, y + box.y2
    return float(sums[y2, x2] - sums[y1, x2] - sums[y2, x1] + sums[y1, x1]) / (box.width * box.height)


def _read_segments(yellow: MatLike, light: MatLike, x0: int, y0: int) -> int | None:
    best, best_error = None, MAX_SEGMENT_ERROR
    # Slots are not aligned to the pixel. The border of 1 px makes x0, y0 the offset (-1, -1)
    for y in range(y0, y0 + 3):
        for x in range(x0, x0 + 3):
            segments = np.array([_mean(yellow, segment, x, y) for segment in SEGMENTS])
            brightness = np.sort(segments)[-2:].mean()
            if brightness < MIN_BRIGHTNESS:
                continue
            errors = ((segments / brightness - LIT_SEGMENTS) ** 2).mean(axis=1)
            digit = int(errors.argmin())
            if errors[digit] >= best_error:
                continue
            empty = EMPTY_BESIDE_1 if digit == 1 else EMPTY
            if all(_mean(light, box, x, y) < MAX_EMPTY_LIGHT * brightness for box in empty):
                best, best_error = digit, float(errors[digit])
    return best


COOLDOWN_BAR_WIDTH = 129    # aqua pixels when full


def read_cooldown(slot: MatLike) -> int | None:
    """How far a cat has recharged in percent, or None if it is not recharging.
    A bar of only aqua and black covers the price then."""
    b, g, r = cv2.split(slot[86:106, 8:143])
    is_aqua = (b > 245) & (g > 245) & (r < 10)
    is_black = (b < 10) & (g < 10) & (r < 10)
    if not (is_aqua | is_black).all():
        return None
    return min(100, round(100 * int(is_aqua[10].sum()) / COOLDOWN_BAR_WIDTH))


# The label over a cat whose spirit can be summoned. It pulses in brightness and appears while the cat recharges
SUMMONABLE = read_image(ASSET_DIR / "summonable.png", cv2.IMREAD_GRAYSCALE)
SUMMONABLE_AREA = Box(28, 39, 98, 38, width_height=True)    # inside a slot, 3 px around the label
SUMMONABLE_THRESHOLD = 0.8


def is_summonable(slot: MatLike) -> bool:
    area = cv2.cvtColor(crop(slot, SUMMONABLE_AREA), cv2.COLOR_BGR2GRAY)
    return float(cv2.matchTemplate(area, SUMMONABLE, cv2.TM_CCOEFF_NORMED).max()) > SUMMONABLE_THRESHOLD


@dataclass(frozen=True)
class Slot:
    price: int | None       # None when there is no cat, or its price is hidden
    cooldown: int | None = None     # percent recharged, or None when it is not cooling down
    summonable: bool = False    # its spirit is ready; the cat itself is usually still cooling down

    @property
    def cooling_down(self) -> bool:
        return self.cooldown is not None


def read_slots(screen: MatLike) -> list[Slot]:
    slots = []
    for box in SLOTS:
        image = crop(screen, box)
        cooldown = read_cooldown(image)
        slots.append(Slot(read_price(image) if cooldown is None else None, cooldown, is_summonable(image)))
    return slots
