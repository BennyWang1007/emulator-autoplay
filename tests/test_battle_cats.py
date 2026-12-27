import re
import tomllib

import numpy as np
import pytest

from autoplay.games.battle_cats.battle import Battle, choose_cats, identify_team
from autoplay.games.battle_cats.expedition import create_expedition
from autoplay.games.battle_cats.reader import SLOTS, crop, read_money, read_price, read_slots
from autoplay.games.battle_cats.units import Unit, UnitCatalog, load_catalog
from conftest import FIXTURES
from test_runner import FakeTool

MONEY_IMAGES = sorted((FIXTURES / "battle_cats/budget").glob("budget_img_*.png"))
COOLING = "cooling down"
COOLDOWN_TOLERANCE = 3      # percent

# Read off the screenshots by eye
SCREENS = {
    "battle_slot_cooling_down.png": ((915, 16500), [75, 150, 240, COOLING, 675, 5100, 4050, 4800, 6000, 4050]),
    "battle_money_full.png": ((10500, 10500), [75, 150, 240, 690, 675, 5100, 4050, 4800, 6000, 4050]),
    "battle_training.png": ((3542, 7500), [600, 150, 240, 675, 2250, COOLING, 5100, 4500, 5100, 4050]),
}
BATTLE_SCREENS = FIXTURES / "battle_cats/battle_screens"
ANSWERS = tomllib.loads((BATTLE_SCREENS / "answers.toml").read_text(encoding="utf-8"))
BUTTON_SCREENS = FIXTURES / "battle_cats/buttons"
BUTTONS = tomllib.loads((BUTTON_SCREENS / "answers.toml").read_text(encoding="utf-8"))
EXPEDITION_SCREENS = FIXTURES / "battle_cats/expedition"
EXPEDITION = tomllib.loads((EXPEDITION_SCREENS / "answers.toml").read_text(encoding="utf-8"))
MENU = "energy_menu.png"
CATAMIN = "unable_continue.png"            # "要使用1個喵力達A嗎？"
CONTINUE = "continue_for_cat_food.png"      # "要使用30個貓罐頭…復活嗎？"


@pytest.fixture
def screen(load_image):
    return lambda name: load_image(f"battle_cats/{name}")


# ---- Money and prices ----
@pytest.mark.parametrize("path", MONEY_IMAGES, ids=lambda path: path.stem)
def test_money_over_different_scenery(load_image, path):
    # budget_img_{money}_{maximum}.png, cut from the top right of the screen
    screen = np.zeros((900, 1600, 3), np.uint8)
    screen[14:72, 1106:1552] = load_image(f"battle_cats/budget/{path.name}")
    assert read_money(screen) == tuple(map(int, re.findall(r"\d+", path.stem)))


@pytest.mark.parametrize("name", SCREENS)
def test_money_and_prices(screen, name):
    money, prices = SCREENS[name]
    assert read_money(screen(name)) == money
    assert [COOLING if slot.cooling_down else slot.price for slot in read_slots(screen(name))] == prices


@pytest.mark.parametrize("name", [MENU, CONTINUE, "re_explore.png", "unable_continue.png"])
def test_nothing_is_read_outside_battle(screen, name):
    assert read_money(screen(name)) is None
    assert {slot.price for slot in read_slots(screen(name))} == {None}
    assert identify_team(screen(name)) == [None] * 10


@pytest.mark.parametrize("color", [(0, 0, 0), (255, 255, 255), (0, 220, 255)])
def test_blank_screen_has_no_numbers(color):
    blank = np.full((900, 1600, 3), color, np.uint8)
    assert read_money(blank) is None
    assert read_price(crop(blank, SLOTS[0])) is None


@pytest.mark.parametrize("offset", [(0, 0), (1, -1), (-1, 1)])
@pytest.mark.parametrize("light", [1, 0.55])
def test_prices_survive_dimming_noise_and_shifts(screen, light, offset):
    rng = np.random.default_rng(0)
    name = "battle_money_full.png"
    image = np.roll(screen(name), offset, axis=(0, 1)) * light
    image = np.clip(image + rng.normal(0, 8, image.shape), 0, 255).astype(np.uint8)
    # Some of these cats are darkened already
    bright = [index for index in range(10) if crop(screen(name), SLOTS[index])[86:122, 40:132].max() > 200]
    slots = read_slots(image)
    assert [slots[index].price for index in bright] == [SCREENS[name][1][index] for index in bright]


# ---- Whole battle screens, compared with battle_screens/answers.toml ----
@pytest.fixture(params=ANSWERS["screens"])
def battle(request, screen):
    """(screenshot, its answers)"""
    return screen(f"battle_screens/{request.param}.png"), ANSWERS["screens"][request.param]


def test_battle_screens_all_have_answers():
    assert {path.stem for path in BATTLE_SCREENS.glob("*.png")} == set(ANSWERS["screens"])


def test_battle_money(battle):
    image, answers = battle
    assert read_money(image) == tuple(answers["money"])


def test_battle_team(battle):
    image, answers = battle
    assert [unit and f"{unit.name} {unit.form}" for unit in identify_team(image)] == ANSWERS["teams"][answers["team"]]


def test_battle_slots(battle):
    image, answers = battle
    slots = read_slots(image)
    assert len(slots) == len(answers["slots"])
    for index, (slot, answer) in enumerate(zip(slots, answers["slots"])):
        shown, *label = answer.split()
        assert slot.summonable == (label == ["可召喚"]), index
        if shown.endswith("%"):
            assert slot.price is None, index
            assert slot.cooldown == pytest.approx(int(shown[:-1]), abs=COOLDOWN_TOLERANCE), index
        else:
            assert (slot.price, slot.cooldown) == (int(shown), None), index


# ---- Cats ----
def test_identifies_cats_and_forms(screen):
    assert [(unit.name, unit.form) for unit in identify_team(screen("battle_training.png"))] == [
        ("貓茶水名譽客座教授", 3), ("大狂亂橡皮貓", 3), ("跳跳殭屍貓", 3), ("康康舞貓", 3), ("獄炎鬼喵魔", 3),
        ("漆黑魔女凱斯莉", 2), ("斷命之王黑暗佛挪", 2), ("曉光之伊邪那岐", 2), ("天命之王佛挪", 2), ("京坂七穗・真", 2),
    ]


def test_prices_agree_with_the_identified_cats(screen):
    # Chapter 2 prices are 1.5 times the base price
    name = "battle_money_full.png"
    assert [unit.base_price * 1.5 for unit in identify_team(screen(name))] == SCREENS[name][1]


def test_catalog_is_complete():
    catalog = load_catalog()
    assert isinstance(catalog, UnitCatalog)
    assert len(catalog.ids) == len(catalog.forms) == len(catalog.names) == len(catalog.prices) > 2000
    assert set(catalog.forms) == {1, 2, 3, 4}
    assert str(Unit(0, 1, "貓咪", 50, 1.0)) == "貓咪（1 階）"


# ---- Deploying ----
def test_choose_cats_by_priority_within_the_money(screen):
    image = screen("battle_slot_cooling_down.png")        # 915; slot 3 is cooling down
    assert choose_cats(image, range(10)) == [0, 1, 2]       # 75 + 150 + 240, then 675 is too much
    assert choose_cats(image, [4, 3, 2, 1, 0]) == [4, 2]    # 675 + 240 = 915
    assert choose_cats(screen(MENU), range(10)) == []


class CatTool(FakeTool):
    def click_in_order_unscaled(self, positions):
        self.clicks.append(list(positions))

    def click_center(self):
        self.clicks.append("center")

    def click_unscaled(self, x, y):
        self.clicks.append((x, y))

    def pause(self):
        self.clicks.append("pause")

    def register_hotkey(self, key, callback):
        self.hotkeys = {**getattr(self, "hotkeys", {}), key: callback}


def test_battle_deploys_and_can_be_switched_off(screen):
    image = screen("battle_slot_cooling_down.png")
    tool = CatTool([image, image])
    battle = Battle(tool, priority=[4, 2], sleep=lambda seconds: battle.toggle_deploying())
    battle.run()
    assert tool.clicks == [[(1160, 693), (795, 693)]]


@pytest.mark.parametrize("name, click", [(CONTINUE, "pause"), (MENU, None)])
def test_battle_menus(screen, name, click):
    tool = CatTool([screen(name)])
    Battle(tool, sleep=lambda seconds: None).run()
    assert tool.clicks == ([click] if click else [])


def test_button_screens_all_have_answers():
    assert {path.stem for path in BUTTON_SCREENS.glob("*.png")} == set(BUTTONS)


@pytest.mark.parametrize("use_catamin", [False, True])
@pytest.mark.parametrize("name", BUTTONS)
def test_presses_the_right_button(screen, name, use_catamin):
    answer = BUTTONS[name]
    tool = CatTool([screen(f"buttons/{name}.png")])
    rule = Battle(tool, use_catamin=use_catamin, sleep=lambda seconds: None).runner.step()
    assert (rule and rule.name) == answer.get("rule")
    if "button" in answer:
        [(x, y)] = tool.clicks
        x1, y1, x2, y2 = answer["button"]
        assert x1 < x < x2 and y1 < y < y2
    else:
        without_button = {"conversation": ["center"], "needs cat food, pausing": ["pause"]}
        assert tool.clicks == without_button.get(answer.get("rule"), [])


YES = (609, 605)


@pytest.mark.parametrize("use_catamin, click", [(False, "pause"), (True, YES)])
def test_catamin_is_used_only_when_allowed(screen, use_catamin, click):
    tool = CatTool([screen(CATAMIN)])
    Battle(tool, use_catamin=use_catamin, sleep=lambda seconds: None).run()
    assert tool.clicks == [click if click == "pause" else pytest.approx(click, abs=20)]


def test_f10_switches_catamin(screen):
    tool = CatTool([screen(CATAMIN)] * 3)
    battle = Battle(tool, sleep=lambda seconds: tool.hotkeys["f10"](None))
    battle.run()        # the switch is used after every screenshot
    assert [click == "pause" for click in tool.clicks] == [False, True, False]


def test_other_items_are_not_taken_for_catamin_a(screen):
    image = screen(CATAMIN).copy()
    image[347:390, 900:930] = (36, 45, 51)      # without the A
    for shown in (image, screen(CONTINUE)):
        tool = CatTool([shown])
        Battle(tool, use_catamin=True, sleep=lambda seconds: None).run()
        assert tool.clicks == ["pause"]


def hide_need_label(image):
    image = image.copy()
    image[430:490, 950:1300] = 0
    return image


def hide_question(image):
    image = image.copy()
    image[510:670, 340:1260] = 40
    return image


@pytest.mark.parametrize("change", [lambda image: image, hide_need_label, hide_question])
@pytest.mark.parametrize("create", [
    lambda tool: Battle(tool, sleep=lambda seconds: None),
    lambda tool: create_expedition(tool, sleep=lambda seconds: None),
])
def test_never_spends_cat_food(screen, create, change):
    # Either sign of the cost is enough to pause instead of clicking yes
    tool = CatTool([change(screen(CONTINUE))])
    create(tool).run()
    assert tool.clicks == ["pause"]


@pytest.mark.parametrize("name, click", [
    (MENU, (800, 356)),                     # a window in front of the energy drinks
    ("re_explore.png", (1528, 132)),
    ("battle_slot_cooling_down.png", (800, 570)),     # nothing to do: tap the middle
])
def test_expedition(screen, name, click):
    tool = CatTool([screen(name)])
    create_expedition(tool, sleep=lambda seconds: None).run()
    assert tool.clicks == [click]


def test_expedition_screens_all_have_answers():
    assert {path.stem for path in EXPEDITION_SCREENS.glob("*.png")} == set(EXPEDITION)


@pytest.mark.parametrize("name", EXPEDITION)
def test_expedition_presses_the_right_button(screen, name):
    tool = CatTool([screen(f"expedition/{name}.png")])
    rule = create_expedition(tool, sleep=lambda seconds: None).step()
    assert rule and rule.name == EXPEDITION[name]["rule"]
    [(x, y)] = tool.clicks
    x1, y1, x2, y2 = EXPEDITION[name]["button"]
    assert x1 < x < x2 and y1 < y < y2


def test_clicks_are_held(screen):
    # The game misses taps that are released at once
    tool = CatTool([screen(MENU)])
    Battle(tool)
    assert tool.hold_ms >= 100
