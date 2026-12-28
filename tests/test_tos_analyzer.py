import cv2
import numpy as np
import pytest

from autoplay.config import config
from autoplay.games.tos.analyzer import CardScreenAnalyzer, MergedCard
from conftest import FIXTURES

FULL_TEAM = "tos/battle_terry_emilia.png"
FULL_TEAM_IDS = [2771, 10857, 2924, 2092, 2924, 2771]
FULL_TEAM_AVAILS = [True, True, False, False, True, True]


@pytest.fixture
def analyzer():
    return CardScreenAnalyzer(screen_size=(900, 1600), dont_load_templates=True)


@pytest.fixture(scope="module")
def card_analyzer():
    """An analyzer holding only the cards these tests need; loading all 5000+ is slow."""
    if not config.tos_card_dir.is_dir():
        pytest.skip(f"card images not found in {config.tos_card_dir}")
    analyzer = CardScreenAnalyzer(screen_size=(900, 1600), dont_load_templates=True)
    for card_id in {*FULL_TEAM_IDS, analyzer.name_to_id("雷姆")}:
        path = next(config.tos_card_dir.glob(f"{card_id:04d}i.png"))
        safezone, blur = analyzer.load_and_process_template(
            str(path), analyzer.icon_size, analyzer.get_card_safezone_template
        )
        analyzer.template_safezone_cache[card_id] = safezone
        analyzer.template_safezone_blur_cache[card_id] = blur
    return analyzer


@pytest.mark.card_images
def test_identifies_team_members(card_analyzer, load_image):
    card_analyzer.set_screen(load_image(FULL_TEAM))
    assert card_analyzer.get_member_ids_and_avails() == list(zip(FULL_TEAM_IDS, FULL_TEAM_AVAILS))


@pytest.mark.card_images
def test_position_and_avail(card_analyzer, load_image):
    card_analyzer.set_screen(load_image(FULL_TEAM))
    terry = card_analyzer.name_to_id("terry")
    emilia = card_analyzer.name_to_id("愛蜜莉雅與帕克")
    assert card_analyzer.test_position_and_avail(0, terry) == (True, True)
    assert card_analyzer.test_position_and_avail(1, emilia) == (True, True)
    assert card_analyzer.test_position_and_avail(2, 2924) == (True, False)
    assert card_analyzer.test_position_and_avail(0, emilia) == (False, False)


@pytest.mark.card_images
def test_finds_coleader(card_analyzer, load_image):
    card_analyzer.set_screen(load_image("tos/coleader_list_terry.png"))
    found, (x, y) = card_analyzer.test_choose_coleader("terry")
    assert found
    assert 0 <= x < 900 and 0 <= y < 1600
    assert card_analyzer.test_choose_coleader("雷姆") == (False, (0, 0))


@pytest.mark.parametrize("filename, expected", [
    ("battle_terry_double_skills.png", (True, (2, 0))),
    ("battle_moriarty_chrono.png", (True, (4, 0))),
    ("battle_terry_emilia.png", (True, (2, 1))),
    ("battle_chrono_hidden_runes.png", (True, (5, 3))),
    ("battle_moriarty.png", (False, (-1, -1))),
])
def test_chrono_icon(analyzer, load_image, filename, expected):
    analyzer.set_screen(load_image(f"tos/{filename}"))
    assert analyzer.test_chrono_icon() == expected


def test_double_skill_icons(analyzer, load_image):
    analyzer.set_screen(load_image("tos/battle_terry_double_skills.png"))
    has_icons = [all(analyzer.test_double_skill_avail(pos)) for pos in range(6)]
    assert has_icons == [False, True, True, True, True, False]


@pytest.mark.parametrize("filename, boxes", [
    ("skill_menu.png", 2),
    ("skill_menu_tall.png", 2),
    ("skill_menu_combo_odin.png", 3),
    ("skill_menu_combo_dihong.png", 2),
    ("skill_menu_combo_xuanyuan.png", 2),
    ("no_stamina.png", 0),              # also has a confirm button
    ("battle_terry_double_skills.png", 0),
])
def test_finds_every_box_of_a_skill_menu(analyzer, load_image, filename, boxes):
    analyzer.set_screen(load_image(f"tos/{filename}"))
    assert len(analyzer.find_skill_boxes()) == boxes


DATE_TEAM = [("阿賴耶識", False), ("炎魔 ‧ 五河琴里", True), ("狂戰士 ‧ 八舞耶俱矢與八舞夕弦", False),
             ("天使 ‧ 鳶一折紙", True), ("夢魘 ‧ 時崎狂三", True), ("帝釋天", False)]


@pytest.mark.card_images
@pytest.mark.parametrize("filename", ["date_low", "date_leader", "date_middle"])
def test_recognises_cards_that_changed_their_picture(analyzer, load_image, filename):
    """All in high spirits, every attribute, and the last two with another picture than before the battle."""
    try:
        analyzer.load_cards([name for name, _ in DATE_TEAM])
    except FileNotFoundError as error:
        pytest.skip(str(error))
    screen = np.zeros((1600, 900, 3), np.uint8)
    screen[570:725] = load_image(f"tos_card_effects/{filename}.png")
    analyzer.set_screen(screen)
    team = [(analyzer.name_to_id(name), ready) for name, ready in DATE_TEAM]
    assert analyzer.get_member_ids_and_avails() == team
    for card_id, _ in team:
        matches = [analyzer.test_position_and_avail(slot, card_id) for slot in range(6)]
        assert matches == [(card == card_id, card == card_id and ready) for card, ready in team]


# The leader is left out: hearts float over this one as well
TIRED_TEAM = {1: ("炎魔 ‧ 五河琴里", True), 2: ("狂戰士 ‧ 八舞耶俱矢與八舞夕弦", False), 3: ("瑪莉安貝爾與格蘭貝爾", True),
              4: ("夢魘 ‧ 時崎狂三", True), 5: ("貪嗔癡愛 ‧ 潘金蓮", True)}


@pytest.mark.card_images
@pytest.mark.parametrize("filename, hidden", [("tired_fire", ()), ("tired_all", ()), ("tired_hidden", (3,))])
def test_recognises_tired_cards(analyzer, load_image, filename, hidden):
    """A red band sweeps up over them; its edge may hide a card, which must not look like a used skill."""
    try:
        analyzer.load_cards([name for name, _ in TIRED_TEAM.values()])
    except FileNotFoundError as error:
        pytest.skip(str(error))
    screen = np.zeros((1600, 900, 3), np.uint8)
    screen[570:725] = load_image(f"tos_card_effects/{filename}.png")
    analyzer.set_screen(screen)
    for card_slot, (name, ready) in TIRED_TEAM.items():
        for slot in TIRED_TEAM:
            here = slot == card_slot and slot not in hidden
            assert analyzer.test_position_and_avail(slot, analyzer.name_to_id(name)) == (here, here and ready)


def test_only_one_screen_waits_for_runes_to_be_tapped(analyzer, load_image):
    for path in sorted((FIXTURES / "tos").iterdir()):
        analyzer.set_screen(load_image(f"tos/{path.name}"))
        assert analyzer.is_tapping_runes() == (path.name == "skill_tap_runes.png"), path.name


# ---- Cards in high spirits (亢奮): a green band sweeps down over them ----
EXCITED = {2: "破厄天弓 ‧ 帝鴻", 3: "鯉躍天翔 ‧ 軒轅"}
BANDS = ["no_band", "faint", "low", "lower", "high"]


def show_excited(analyzer, load_image, name):
    """The images hold only these two cards; put them back where they were on the screen."""
    screen = np.zeros((1600, 900, 3), np.uint8)
    screen[570:725, 300:600] = load_image(f"tos_card_effects/{name}.png")
    analyzer.set_screen(screen)


def check_excited(analyzer):
    for card_slot, name in EXCITED.items():
        for slot in EXCITED:
            expected = (slot == card_slot, slot == card_slot)
            assert analyzer.test_position_and_avail(slot, analyzer.name_to_id(name)) == expected


@pytest.mark.parametrize("band", BANDS)
def test_recognises_a_card_below_the_green_band(analyzer, load_image, band):
    show_excited(analyzer, load_image, "no_band")
    for slot, name in EXCITED.items():
        box = analyzer.card_safezone_boxes[slot]
        card = analyzer.screen[box.y1:box.y2, box.x1:box.x2].copy()
        analyzer.template_safezone_blur_cache[analyzer.name_to_id(name)] = cv2.GaussianBlur(card, (5, 5), 0)
    show_excited(analyzer, load_image, band)
    check_excited(analyzer)


@pytest.mark.card_images
@pytest.mark.parametrize("band", BANDS)
def test_recognises_the_card_image_below_the_green_band(analyzer, load_image, band):
    try:
        analyzer.load_cards(EXCITED.values())
    except FileNotFoundError as error:
        pytest.skip(str(error))
    show_excited(analyzer, load_image, band)
    check_excited(analyzer)


@pytest.mark.card_images
@pytest.mark.parametrize("filename", ["all_band", "all_leader_flash"])
def test_recognises_a_whole_team_in_high_spirits(analyzer, load_image, filename):
    tyr, odin, dihong, xuanyuan = "超然焚烈· 提爾", "眾生天命 ‧ 主神奧丁", EXCITED[2], EXCITED[3]
    try:
        analyzer.load_cards([tyr, odin, dihong, xuanyuan])
    except FileNotFoundError as error:
        pytest.skip(str(error))
    screen = np.zeros((1600, 900, 3), np.uint8)
    screen[570:725] = load_image(f"tos_card_effects/{filename}.png")
    analyzer.set_screen(screen)
    # The two in the middle have just used their energy, so they are lower and cannot be used
    team = [(tyr, True), (odin, True), (dihong, False), (xuanyuan, False), (None, False), (tyr, True)]
    for name in (tyr, odin, dihong, xuanyuan):
        matches = [analyzer.test_position_and_avail(slot, analyzer.name_to_id(name)) for slot in range(6)]
        assert matches == [(card == name, card == name and ready) for card, ready in team]


@pytest.mark.parametrize("start, end, grid_route", [
    ((2, 1), (0, -1), [(2, 1), (1, 1), (0, 1), (0, 0), (0, -1)]),
    ((5, 4), (0, 0), [(5, 4), (4, 4), (3, 4), (2, 4), (1, 4), (0, 4), (0, 3), (0, 2), (0, 1), (0, 0)]),
    ((1, 1), (1, 1), [(1, 1)]),
])
def test_simple_route(analyzer, start, end, grid_route):
    assert analyzer.gen_simple_route(start, end) == [analyzer.grid_to_coords(pos) for pos in grid_route]


def test_grid_to_coords_returns_rune_centre(analyzer):
    assert analyzer.grid_to_coords((0, 0)) == (75, 845)
    assert analyzer.grid_to_coords((5, 4)) == (825, 1445)


@pytest.mark.parametrize("filename, expected", [
    ("raid_slifer_ready.png", []),
    ("raid_slifer_toggle_on.png", [2]),
    ("battle_terry_double_skills.png", [0, 5]),     # terry, as leader and co-leader
    ("battle_terry_emilia.png", []),
])
def test_skill_on(analyzer, load_image, filename, expected):
    analyzer.set_screen(load_image(f"tos/{filename}"))
    assert [slot for slot in range(6) if analyzer.is_skill_on(slot)] == expected


@pytest.mark.card_images
def test_slifer_team_on_a_real_battle(analyzer, load_image):
    team = ["闇遊戲&歐西里斯的天空龍", "海馬瀨人&青眼白龍", "海馬瀨人&歐貝利斯克的巨神兵", None,
            "武藤遊戲&破壞龍鋼多拉", "武藤遊戲&破壞龍鋼多拉"]
    try:
        analyzer.load_cards({name for name in team if name})
    except FileNotFoundError as error:
        pytest.skip(str(error))
    analyzer.set_screen(load_image("tos/raid_slifer_ready.png"))
    for name in {name for name in team if name}:
        matches = [analyzer.test_position_and_avail(slot, analyzer.name_to_id(name)) for slot in range(6)]
        assert matches == [(card == name, card == name) for card in team]


@pytest.mark.parametrize("filename, locked", [
    ("raid_skills_locked.png", True),
    ("raid_skills_locked_no_badge.jpg", True),
    ("unlock_before.jpg", True),        # another level and team
    ("unlock_after.jpg", False),
    ("move_after.jpg", False),
    ("raid_slifer_ready.png", False),
    ("raid_slifer_toggle_on.png", False),
    ("battle_terry_emilia.png", False),     # some cards are on cooldown
    ("battle_terry_double_skills.png", False),
])
def test_skill_locked(analyzer, load_image, filename, locked):
    analyzer.set_screen(load_image(f"tos/{filename}"))
    assert [analyzer.is_skill_locked(slot) for slot in range(6)] == [locked] * 6


@pytest.mark.card_images
def test_unlock_card_is_recognised_once_the_chains_are_gone(analyzer, load_image):
    keith = "盜賊基斯&左輪手槍龍"
    try:
        analyzer.load_cards([keith])
    except FileNotFoundError as error:
        pytest.skip(str(error))
    for filename, found in (("unlock_before.jpg", False), ("move_after.jpg", True)):
        analyzer.set_screen(load_image(f"tos/{filename}"))
        slots = [slot for slot in range(6) if analyzer.test_position_and_avail(slot, analyzer.name_to_id(keith))[0]]
        assert slots == ([3] if found else [])


def test_move_swapped_the_runes_on_a_real_board(analyzer, load_image):
    """Taken before and after a real drag from (0, 0) to (0, 1)."""
    def rune(filename, position):
        x, y = analyzer.grid_to_coords(position)
        return load_image(f"tos/{filename}")[y - 10:y + 40, x - 40:x + 10].astype(float).mean(axis=(0, 1))

    def difference(position_before, position_after):
        return abs(rune("move_before.jpg", position_before) - rune("move_after.jpg", position_after)).max()

    assert max(difference((0, 0), (0, 1)), difference((0, 1), (0, 0)), difference((0, 2), (0, 2))) < 15
    assert min(difference((0, 0), (0, 0)), difference((0, 1), (0, 1))) > 50


def test_a_picture_belongs_to_one_card():
    groups = CardScreenAnalyzer.OTHER_LOOKS, CardScreenAnalyzer.MERGED_LOOKS
    looks = [look for group in groups for card_looks in group.values() for look in card_looks]
    assert len(looks) == len(set(looks)) == len(CardScreenAnalyzer.BASE_LOOK)
    assert not set(looks) & {card for group in groups for card in group}


# ---- Cards that fill several positions ----
def show_team(analyzer, image):
    screen = np.zeros((1600, 900, 3), np.uint8)
    screen[570:725] = image
    analyzer.set_screen(screen)


@pytest.mark.card_images
@pytest.mark.parametrize("lower", [0, 10])      # a card that is not ready is 10 pixels lower
def test_recognises_a_merged_card(analyzer, load_image, lower):
    exodia = "被封印的艾克佐迪亞"
    try:
        analyzer.load_cards([exodia])
    except FileNotFoundError as error:
        pytest.skip(str(error))
    team = load_image("tos_card_effects/merged_exodia.png")
    team[lower:, :745] = team[:len(team) - lower, :745].copy()
    show_team(analyzer, team)
    ready = lower == 0
    assert analyzer.find_merged_cards() == [MergedCard(slot=0, cells=5, look=60203, card_id=11277, ready=ready)]
    assert analyzer.get_member_ids_and_avails() == [(11277, ready)] * 5 + [(11277, True)]
    # It is where it begins; the last one is the co-leader, who did not merge
    matches = [analyzer.test_position_and_avail(slot, 11277) for slot in range(6)]
    assert matches == [(True, ready), *[(False, False)] * 4, (True, True)]


@pytest.mark.card_images
def test_finds_no_merged_card_on_other_screens(analyzer, load_image):
    if not config.tos_card_dir.is_dir():
        pytest.skip(f"card images not found in {config.tos_card_dir}")
    for path in config.tos_card_dir.glob("[0-9]*[0-9].png"):
        if path.stem.isdigit() and len(path.stem) in (4, 5):
            analyzer._load_merged(int(path.stem))
    assert len(analyzer.merged_cache) >= 77
    for path in sorted((FIXTURES / "tos_card_effects").iterdir()):
        image = load_image(f"tos_card_effects/{path.name}")
        if image.shape[1] == 900 and path.stem != "merged_exodia":
            show_team(analyzer, image)
            assert analyzer.find_merged_cards() == [], path.name
    for path in sorted((FIXTURES / "tos").glob("*battle*")):
        analyzer.set_screen(load_image(f"tos/{path.name}"))
        assert analyzer.find_merged_cards() == [], path.name
