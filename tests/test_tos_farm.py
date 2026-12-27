"""The Tower of Saviors rules, played against real screenshots with a fake device."""
from dataclasses import replace

import pytest

from autoplay.core.templates import TemplateManifest
from autoplay.games.tos import ASSET_DIR
from autoplay.games.tos.analyzer import CardScreenAnalyzer
from autoplay.games.tos.farm import EMPTY_COLEADER_SLOTS, POPUPS, START_BUTTONS, Farm
from autoplay.games.tos.profile import available_profiles, load_profile
from test_runner import FakeTool

RAID, GUILD, TERRY = "討伐戰_阿賴耶識", "公會任務_terry", "刷關_terry"

BATTLE = "tos/battle_moriarty.png"
PREPARE = "tos/prepare_moriarty.png"
PREPARE_NEW_UI = "tos/prepare_terry.png"
NO_COLEADER = "tos/prepare_no_coleader.png"
NO_COLEADER_OLD_UI = "tos/prepare_no_coleader_2024.png"
CONFIRM_COLEADER = "tos/confirm_coleader.png"
NO_STAMINA = "tos/no_stamina.png"
BATTLE_END = "tos/battle_end.png"

START = (740, 1480)
AGAIN = (740, 1460)
MOVE = ("move", (75, 845), (75, 995))


class FakeAnalyzer(CardScreenAnalyzer):
    """No card images needed: the test says which (slot, card) are ready."""

    def __init__(self):
        super().__init__((900, 1600), dont_load_templates=True)
        self.ready = set()

    def test_position_and_avail(self, pos_index, card_id):
        ready = (pos_index, card_id) in self.ready
        return ready, ready

    def test_choose_coleader(self, name):
        return False, (0, 0)


class FarmTool(FakeTool):
    def click_unscaled(self, x, y):
        self.clicks.append((x, y))

    def move_route(self, route, max_offset=0):
        self.clicks.append(("move", *route))


@pytest.fixture
def play(load_image):
    def play(profile, *screens, ready=(), **overrides):
        tool = FarmTool(load_image(BATTLE) * 0 if screen is None else load_image(screen) for screen in screens)
        analyzer = FakeAnalyzer()
        analyzer.ready = {(slot, analyzer.name_to_id(card)) for slot, card in ready}
        farm = Farm(tool, replace(load_profile(profile), **overrides), analyzer, sleep=lambda seconds: None)
        farm.run()
        return farm, tool
    return play


@pytest.mark.parametrize("name", available_profiles())
def test_profiles_only_use_known_templates_and_cards(name):
    profile = load_profile(name)
    templates = TemplateManifest(ASSET_DIR).entries.keys()
    assert {*profile.potions, *profile.level_names, *START_BUTTONS, *EMPTY_COLEADER_SLOTS, *POPUPS} <= templates
    assert {profile.coleader, *(skill.card for skill in profile.skills)} <= CardScreenAnalyzer.NAME_TO_ID.keys()


def test_unknown_profile_and_setting(tmp_path):
    with pytest.raises(ValueError, match="No profile"):
        load_profile("nope")
    (tmp_path / "typo.toml").write_text("max_play = 3", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown setting max_play"):
        load_profile("typo", tmp_path)


@pytest.mark.parametrize("screen, click", [
    (NO_COLEADER, (804, 468)),
    (NO_COLEADER_OLD_UI, (804, 482)),
    (CONFIRM_COLEADER, (564, 1068)),
    (PREPARE, START),
    (PREPARE_NEW_UI, (740, 1512)),
    (BATTLE_END, AGAIN),
    (None, None),
])
@pytest.mark.parametrize("profile", [RAID, GUILD, TERRY])
def test_single_screens(play, profile, screen, click):
    _, tool = play(profile, screen)
    assert tool.clicks == ([click] if click else [])


def test_raid_finishes_its_last_battle(play):
    farm, tool = play(RAID, PREPARE, BATTLE, BATTLE_END, PREPARE, BATTLE, BATTLE_END, PREPARE, max_plays=2)
    assert tool.clicks == [START, MOVE, AGAIN, START, MOVE]
    assert farm.plays == 2


def test_raid_counts_battles_without_an_end_screen(play):
    farm, tool = play(RAID, PREPARE, BATTLE, None, PREPARE, BATTLE, None, PREPARE, PREPARE, max_plays=2)
    assert tool.clicks == [START, MOVE, START, MOVE]
    assert farm.plays == 2


def test_start_button_that_needs_a_second_click_is_one_battle(play):
    farm, _ = play(TERRY, PREPARE, PREPARE, BATTLE_END, None, max_plays=5)
    assert farm.plays == 1


def test_guild_skills_are_used_once_in_order(play):
    team = [(0, "terry"), (1, "三重詠唱‧ 洛伊德"), (2, "祈愛的聖女・艾莉亞")]
    _, tool = play(GUILD, None, None, None, None, PREPARE, None, ready=team)
    assert tool.clicks == [(375, 695), (225, 695), (75, 695), START, (375, 695)]


def test_terry_skill_is_used_whenever_ready(play):
    _, tool = play(TERRY, None, None, ready=[(0, "terry")])
    assert tool.clicks == [(75, 695), (75, 695)]


@pytest.mark.parametrize("profile, row", [(GUILD, (380, 832)), (TERRY, (380, 688))])
def test_potion_is_chosen_then_confirmed(play, profile, row):
    farm, tool = play(profile, NO_STAMINA, NO_STAMINA)
    assert tool.clicks == [row, (280, 1374)]
    assert farm.potions_used == 1


def test_never_uses_more_potions_than_allowed(play):
    farm, tool = play(TERRY, NO_STAMINA, NO_STAMINA, NO_STAMINA, NO_STAMINA, max_potions=1)
    assert len(tool.clicks) == 2
    assert len(tool.screens) == 1


@pytest.mark.card_images
def test_loads_only_the_cards_it_needs():
    from autoplay.config import config
    if not config.tos_card_dir.is_dir():
        pytest.skip(f"card images not found in {config.tos_card_dir}")
    analyzer = CardScreenAnalyzer((900, 1600), dont_load_templates=True)
    analyzer.load_cards(["terry", "阿賴耶識"])
    assert analyzer.template_safezone_cache.keys() == {2771, 11128}
    with pytest.raises(ValueError, match="Unknown card"):
        analyzer.load_cards(["nobody"])
