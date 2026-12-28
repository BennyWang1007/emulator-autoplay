import pytest

from autoplay.config import config
from autoplay.games.tos.analyzer import CardScreenAnalyzer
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


def test_only_one_screen_waits_for_runes_to_be_tapped(analyzer, load_image):
    for path in sorted((FIXTURES / "tos").iterdir()):
        analyzer.set_screen(load_image(f"tos/{path.name}"))
        assert analyzer.is_tapping_runes() == (path.name == "skill_tap_runes.png"), path.name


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
