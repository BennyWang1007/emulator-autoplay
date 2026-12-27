import re

import numpy as np
import pytest

from battle_cat import get_budgets, get_slot_prices, get_slot_value, read_budget
from conftest import FIXTURES

BUDGET_IMAGES = sorted((FIXTURES / "battle_cats/budget").glob("budget_img_*.png"))


@pytest.mark.parametrize("path", BUDGET_IMAGES, ids=lambda path: path.stem)
def test_read_budget(load_image, path):
    # budget_img_{budget}_{max budget}.png
    expected = tuple(map(int, re.findall(r"\d+", path.stem)))
    assert read_budget(load_image(f"battle_cats/budget/{path.name}")) == expected


# Expected values were read off the screenshots by eye. Cats on cooldown are 0.
SCREENS = {
    "battle_slot_cooling_down.png": ((915, 16500), [75, 150, 240, 0, 675, 5100, 4050, 4800, 6000, 4050]),
    "battle_money_full.png": ((10500, 10500), [75, 150, 240, 690, 675, 5100, 4050, 4800, 6000, 4050]),
    "battle_training.png": ((3542, 7500), [600, 150, 240, 675, 2250, 0, 5100, 4500, 5100, 4050]),
}


@pytest.mark.parametrize("filename", SCREENS)
def test_budget_from_full_screen(load_image, filename):
    assert get_budgets(load_image(f"battle_cats/{filename}")) == SCREENS[filename][0]


@pytest.mark.parametrize("filename", SCREENS)
def test_slot_prices(load_image, filename):
    assert get_slot_prices(load_image(f"battle_cats/{filename}")) == SCREENS[filename][1]


@pytest.mark.parametrize("color", [(0, 0, 0), (255, 255, 255), (0, 220, 255)])
def test_blank_screen_has_no_numbers(color):
    screen = np.full((900, 1600, 3), color, dtype=np.uint8)
    assert get_budgets(screen) == (0, 0)
    assert get_slot_value(screen[632:754, 350:510]) == 0
