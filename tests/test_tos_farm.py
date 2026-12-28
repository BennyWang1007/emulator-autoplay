"""The Tower of Saviors rules, played against real screenshots with a fake device."""
from dataclasses import replace

import numpy as np
import pytest

from autoplay.core.templates import TemplateManifest
from autoplay.games.tos import ASSET_DIR
from autoplay.games.tos.analyzer import CardScreenAnalyzer
from autoplay.games.tos.farm import EMPTY_COLEADER_SLOTS, LOGIN_PAGES, LOGIN_WINDOWS, POPUPS, START_BUTTONS, Farm
from autoplay.games.tos.profile import COLEADER_FILTERS, Profile, Skill, available_profiles, load_profile
from conftest import FIXTURES
from test_runner import FakeTool

RAID, GUILD, TERRY = "討伐戰_帝釋天", "公會任務_terry", "刷關_terry"
MORIARTY = "討伐戰_莫里亞蒂"
SLIFER = "討伐戰_天空龍_20261227"

BATTLE = "tos/battle_moriarty.png"
PREPARE = "tos/prepare_moriarty.png"
PREPARE_NEW_UI = "tos/prepare_terry.png"
NO_COLEADER = "tos/prepare_no_coleader.png"
NO_COLEADER_OLD_UI = "tos/prepare_no_coleader_2024.png"
CONFIRM_COLEADER = "tos/confirm_coleader.png"
NO_STAMINA = "tos/no_stamina.png"
COLEADER_LIST = "tos/coleader_list_terry.png"
SKILL_MENU = "tos/skill_menu.png"
SKILL_MENU_TALL = "tos/skill_menu_tall.png"
ELEMENT_CIRCLE = "tos/skill_element_circle.png"
TAP_RUNES = "tos/skill_tap_runes.png"
COMBO_TWO_SKILLS = "tos/skill_menu_combo_odin.png"
COMBO_ONE_SKILL = ("tos/skill_menu_combo_dihong.png", "tos/skill_menu_combo_xuanyuan.png")
RAID_HOME = "tos/raid_home.png"
RAID_CREATE = "tos/raid_create.png"
RAID_CREATE_OLDER_EVENT = "tos/raid_create_older_event.png"
PREPARE_SLIFER = "tos/raid_prepare_slifer.png"
PREPARE_WRONG_TEAM = "tos/raid_prepare_wrong_team.png"
COLEADERS = "tos/coleader_list_unfiltered.png"
COLEADERS_FILTERED = "tos/coleader_list_filtered.png"
FILTER = "tos/coleader_filter.png"
FILTER_ON = "tos/coleader_filter_dark_dragon.png"
LOCKED = "tos/raid_skills_locked.png"
LOCKED_NO_BADGE = "tos/raid_skills_locked_no_badge.jpg"
BATTLE_END = "tos/battle_end.png"

START = (740, 1480)
AGAIN = (740, 1460)
MOVE = ("move", (75, 845), (75, 995))


class FakeAnalyzer(CardScreenAnalyzer):
    """No card images needed: the test says which (slot, card) are ready, and which double skills."""

    def __init__(self):
        super().__init__((900, 1600), dont_load_templates=True)
        self.ready = set()
        self.double_skills = (False, False)
        self.cooldown_cards = set()
        self.toggle_taps = {}       # slot: taps still needed to switch the skill on
        self.on_cooldown = set()
        self.hidden_looks = 0       # after a tap, how often the cards cannot be seen
        self.hidden = 0
        self.missing = set()        # cards that are not in the team before a battle

    def tapped(self, x, y):
        used = {(slot, card) for slot, card in self.ready
                if (x, y) == self.grid_to_coords((slot, -1)) and card in self.cooldown_cards}
        for slot in self.toggle_taps:
            self.toggle_taps[slot] -= (x, y) == self.grid_to_coords((slot, -1))
        self.hidden = self.hidden_looks
        self.on_cooldown |= used
        self.ready -= used

    def is_skill_on(self, pos_index):
        return self.toggle_taps.get(pos_index, 1) <= 0

    def test_double_skill_avail(self, pos_index):
        return self.double_skills

    def test_position_and_avail(self, pos_index, card_id):
        if self.hidden:
            self.hidden -= 1
            return False, False
        ready = (pos_index, card_id) in self.ready
        return ready or (pos_index, card_id) in self.on_cooldown, ready

    def is_card_in_prepared_team(self, pos_index, name):
        return name not in self.missing

    def test_choose_coleader(self, name):
        return False, (0, 0)


class FarmTool(FakeTool):
    on_tap = staticmethod(lambda x, y: None)

    def click_unscaled(self, x, y):
        self.clicks.append((x, y))
        self.on_tap(x, y)

    def swipe(self, x1, y1, x2, y2, duration):
        self.clicks.append(("swipe", y1 - y2))

    def move_route(self, route, max_offset=0):
        self.clicks.append(("move", *route))


@pytest.fixture
def play(load_image):
    def play(profile, *screens, ready=(), double_skills=(False, False), cooldown=(), toggles=None, missing=(), hidden_looks=0, **overrides):
        profile = load_profile(profile) if isinstance(profile, str) else profile
        tool = FarmTool(load_image(BATTLE) * 0 if screen is None else load_image(screen) for screen in screens)
        analyzer = FakeAnalyzer()
        analyzer.ready = {(slot, analyzer.name_to_id(card)) for slot, card in ready}
        analyzer.double_skills = double_skills
        # Cards that go on cooldown when tapped; the others stay ready
        analyzer.cooldown_cards = set(map(analyzer.name_to_id, cooldown))
        tool.on_tap = analyzer.tapped
        analyzer.missing = set(missing)
        analyzer.hidden_looks = hidden_looks
        analyzer.toggle_taps = dict(toggles or {})
        farm = Farm(tool, replace(profile, **overrides), analyzer, sleep=lambda seconds: None)
        farm.run()
        return farm, tool
    return play


@pytest.mark.parametrize("name", available_profiles())
def test_profiles_only_use_known_templates_and_cards(name):
    profile = load_profile(name)
    templates = TemplateManifest(ASSET_DIR).entries.keys()
    assert {*(f"filter_{name}" for name in COLEADER_FILTERS), *profile.potions, *profile.level_names, *START_BUTTONS, *EMPTY_COLEADER_SLOTS, *POPUPS} <= templates
    assert not profile.leader or profile.leader in CardScreenAnalyzer.NAME_TO_ID
    assert {profile.coleader, *(skill.card for skill in profile.skills if skill.card)} <= CardScreenAnalyzer.NAME_TO_ID.keys()


@pytest.mark.parametrize("profile", [RAID, SLIFER])
def test_claims_raid_rewards_when_there_are_too_many(play, profile):
    _, tool = play(profile, *(f"tos/raid_rewards_{name}.png" for name in ("full", "list", "received", "empty")))
    assert tool.clicks == [(280, 910), (752, 1368), (448, 1108), (89, 245)]


def test_closes_the_message_after_a_spirit_potion(play):
    _, tool = play(SLIFER, "tos/raid_spirit_recovered.png")
    assert tool.clicks == [(468, 712)]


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


def test_skills_are_used_in_order(play):
    team = [(0, "terry"), (1, "三重詠唱‧ 洛伊德"), (2, "祈愛的聖女・艾莉亞")]
    farm, tool = play(GUILD, *[None] * 6, ready=team, cooldown=[card for _, card in team])
    assert tool.clicks == [(375, 695), (225, 695), (75, 695)]
    assert farm.next_skill == 0         # then start over


def test_new_battle_starts_with_the_first_skill(play):
    farm, tool = play(GUILD, None, None, PREPARE, ready=[(2, "祈愛的聖女・艾莉亞")], cooldown=["祈愛的聖女・艾莉亞"])
    assert tool.clicks == [(375, 695), START]
    assert farm.next_skill == 0


def test_skill_without_menu_is_tapped_until_it_works(play):
    farm, tool = play(TERRY, *[None] * 6, ready=[(0, "terry")])
    assert tool.clicks == [(75, 695)] * 3


SLIFER_CARD, OBELISK, BLUE_EYES, GANDORA = (
    "闇遊戲&歐西里斯的天空龍", "海馬瀨人&歐貝利斯克的巨神兵", "海馬瀨人&青眼白龍", "武藤遊戲&破壞龍鋼多拉")


@pytest.mark.parametrize("team", [
    [SLIFER_CARD, BLUE_EYES, OBELISK, None, GANDORA, GANDORA],
    [SLIFER_CARD, GANDORA, OBELISK, BLUE_EYES, None, GANDORA],
])
def test_slifer_team_in_any_order(play, team):
    def tap(slot):
        return (75 + 150 * slot, 695)

    first, second = (slot for slot, card in enumerate(team) if card == GANDORA)
    skill_1, skill_2 = [(450, 606), (280, 1196)], [(450, 925), (280, 1196)]
    farm, tool = play(
        SLIFER,
        None, None,                 # the leader still clears waves by himself: no menu
        None, SKILL_MENU,           # now it opens
        None, None, None, None,     # 巨神兵, whose first tap is missed
        None, None,                 # 青眼白龍, and a look whether it worked
        *[None, SKILL_MENU] * 4,    # both 鋼多拉, twice
        None, SKILL_MENU,           # not finished: the leader's second skill
        BATTLE,                     # move a rune
        *[None, SKILL_MENU] * 2,    # both 鋼多拉 again
        ready=[(slot, card) for slot, card in enumerate(team) if card], cooldown=[BLUE_EYES],
        toggles={team.index(OBELISK): 2},
    )
    assert tool.clicks == [
        tap(0), tap(0), *skill_1,
        tap(team.index(OBELISK)), tap(team.index(OBELISK)),
        tap(team.index(BLUE_EYES)),
        tap(first), *skill_1, tap(second), *skill_1,
        tap(first), *skill_2, tap(second), *skill_2,
        tap(0), *skill_2, MOVE,
        tap(first), *skill_1, tap(second), *skill_1,
    ]
    assert farm.next_skill == 0


def test_skill_that_is_already_on_is_left_alone(play):
    profile = Profile("test", "terry", skills=(Skill("terry", slot=1, toggle=True), Skill("terry", slot=2)))
    _, tool = play(profile, None, None, None, ready=[(1, "terry"), (2, "terry")], cooldown=["terry"], toggles={1: 0})
    assert tool.clicks == [(375, 695)]


def test_waits_until_every_copy_of_a_card_is_seen(play):
    profile = Profile("test", "terry", skills=(Skill("terry", copy=1), Skill("terry", copy=2)))
    _, tool = play(profile, None, None, ready=[(3, "terry")])
    assert tool.clicks == []


@pytest.mark.parametrize("profile", [RAID, SLIFER])
@pytest.mark.parametrize("screen, click", [
    (RAID_HOME, (480, 1064)), (RAID_CREATE, (594, 612)), (RAID_CREATE_OLDER_EVENT, (558, 612)),
])
def test_enters_the_long_raid_of_any_event(play, profile, screen, click):
    _, tool = play(profile, screen)
    (x, y), = tool.clicks
    # Either template may match on the home screen; both are on the row of the long raid
    assert abs(x - click[0]) <= 60 and abs(y - click[1]) <= 4


@pytest.mark.parametrize("menu, choose, box, confirm", [
    (SKILL_MENU, "top", (450, 606), (280, 1196)),
    (SKILL_MENU, "bottom", (450, 926), (280, 1196)),
    (SKILL_MENU_TALL, "top", (450, 634), (280, 1224)),
    (SKILL_MENU_TALL, "bottom", (450, 954), (280, 1224)),
    # A combo skill on top of the skills of the card itself
    *((COMBO_TWO_SKILLS, choose, (450, y), (280, 1337)) for choose, y in (("top", 465), ("middle", 747), ("bottom", 1067))),
    *((menu, choose, (450, y), (280, 1206)) for menu in COMBO_ONE_SKILL for choose, y in (("top", 653), ("bottom", 936))),
])
def test_skill_menu(play, menu, choose, box, confirm):
    profile = Profile("test", "terry", skills=(Skill("terry", slot=1, choose=choose, taps=((10, 20), (30, 40))),))
    _, tool = play(profile, None, menu, ready=[(1, "terry")])
    near(tool.clicks, [(225, 695), box, confirm, (10, 20), (30, 40)])


@pytest.mark.parametrize("menu, cancel", [(SKILL_MENU, (616, 1196)), (COMBO_ONE_SKILL[0], (616, 1206))])
def test_cancels_a_menu_without_a_middle_skill(play, menu, cancel):
    profile = Profile("test", "terry", skills=(Skill("terry", slot=1, choose="middle"),))
    farm, tool = play(profile, None, menu, ready=[(1, "terry")])
    near(tool.clicks, [(225, 695), cancel])
    assert farm.next_skill == 0


def test_skill_is_retried_when_its_menu_does_not_open(play):
    profile = Profile("test", "terry", skills=(Skill("terry", slot=1, choose="top"), Skill("terry", slot=2)))
    farm, tool = play(profile, None, None, None, SKILL_MENU, ready=[(1, "terry"), (2, "terry")])
    near(tool.clicks, [(225, 695), (225, 695), (450, 606), (280, 1196)])
    assert farm.next_skill == 1


@pytest.mark.parametrize("choose, icons, used", [
    ("top", (True, False), True),
    ("bottom", (True, False), False),
    ("bottom", (False, True), True),
    ("middle", (True, False), True),        # skill 1, below a combo skill
    ("middle", (False, True), False),
    ("bottom", (False, False), True),       # no icons on this card, so go by the card itself
    ("", (False, True), True),
])
def test_double_skill_waits_for_the_chosen_skill(play, choose, icons, used):
    profile = Profile("test", "terry", skills=(Skill("terry", slot=1, choose=choose),))
    farm, tool = play(profile, None, SKILL_MENU, ready=[(1, "terry")], double_skills=icons)
    assert bool(tool.clicks) == used


def test_never_confirms_a_window_that_is_not_a_skill_menu(play):
    # This one also has a confirm button, and its first choice costs a magic stone
    profile = Profile("test", "terry", skills=(Skill("terry", slot=1, choose="top"),))
    farm, tool = play(profile, None, NO_STAMINA, ready=[(1, "terry")])
    assert tool.clicks == [(225, 695)]
    assert farm.next_skill == 0


@pytest.mark.parametrize("cooldown, taps", [((), 2), (("terry",), 1)])
def test_a_card_hidden_after_the_tap_is_looked_at_again(play, cooldown, taps):
    """Without looking again, a tap that did nothing would count as a used skill."""
    profile = Profile("test", "terry", skills=(Skill("terry", slot=1), Skill("terry", slot=2)))
    farm, tool = play(profile, *[None] * (1 + 3) * taps, ready=[(1, "terry")], cooldown=cooldown, hidden_looks=2)
    assert tool.clicks == [(225, 695)] * taps
    assert farm.next_skill == (1 if cooldown else 0)


def test_finds_a_card_again_that_moved(play):
    """Others merged, so the card is at another position than at the start of the battle."""
    profile = Profile("test", "terry", skills=(Skill("terry"),))
    tool = FarmTool([np.zeros((1600, 900, 3), np.uint8)] * 9)
    analyzer = FakeAnalyzer()
    farm = Farm(tool, profile, analyzer, sleep=lambda seconds: None)
    terry = analyzer.name_to_id("terry")
    farm.card_slots = {"terry": [3]}
    analyzer.ready = {(1, terry)}
    for _ in range(4):
        farm.runner.step()
    assert tool.clicks == []                # it may only be hidden for a moment
    farm.runner.step()
    assert tool.clicks == [(225, 695)]
    assert farm.card_slots == {"terry": [1]}


def test_keeps_the_positions_while_a_copy_cannot_be_seen(play):
    profile = Profile("test", "terry", skills=(Skill("terry", copy=2), Skill("terry", copy=1)))
    farm = Farm(FarmTool([np.zeros((1600, 900, 3), np.uint8)] * 9), profile, FakeAnalyzer(), sleep=lambda seconds: None)
    farm.card_slots = {"terry": [0, 5]}
    farm.analyzer.ready = {(0, farm.analyzer.name_to_id("terry"))}
    for _ in range(8):
        farm.runner.step()
    assert farm.card_slots == {"terry": [0, 5]}


# ---- What follows a skill: runes to tap on the board, or to pick in a circle ----
CIRCLE_POSITIONS = {"water": (449, 409), "fire": (782, 645), "earth": (115, 645),
                    "light": (653, 1035), "dark": (245, 1035), "heart": (449, 752)}
OPEN_MENU = [(525, 695), (450, 653), (280, 1206)]


@pytest.mark.parametrize("asked", [1, 3, 6])
@pytest.mark.parametrize("key, screen, runes, taps", [
    ("element_circle", ELEMENT_CIRCLE, tuple(CIRCLE_POSITIONS), list(CIRCLE_POSITIONS.values())),
    ("tap_runes", TAP_RUNES, ((0, 0), (5, 4), (2, 1), (2, 1), (3, 3), (1, 4)),
     [(75, 845), (825, 1445), (375, 995), (375, 995), (525, 1295), (225, 1445)]),
])
def test_picks_runes_after_a_skill(play, key, screen, runes, taps, asked):
    profile = Profile("test", "terry", skills=(
        Skill("terry", slot=3, choose="top", **{key: runes[:asked]}), Skill("terry", slot=2)))
    farm, tool = play(profile, None, COMBO_ONE_SKILL[1], *[screen] * asked, None, ready=[(3, "terry")])
    near(tool.clicks, [*OPEN_MENU, *taps[:asked]])
    assert (farm.next_skill, farm.picking) == (1, False)


@pytest.mark.parametrize("given, asked, picked", [
    (("water", "fire"), 4, ["water", "fire", "fire", "fire"]),      # also when a tap was lost
    (("water", "fire", "dark"), 1, ["water"]),                      # never taps the cards behind the circle
])
def test_the_screen_decides_how_many_runes_to_pick(play, given, asked, picked):
    profile = Profile("test", "terry", skills=(Skill("terry", slot=3, element_circle=given), Skill("terry", slot=2)))
    farm, tool = play(profile, None, *[ELEMENT_CIRCLE] * asked, None, ready=[(3, "terry")])
    near(tool.clicks, [(525, 695), *(CIRCLE_POSITIONS[rune] for rune in picked)])
    assert farm.next_skill == 1


def test_hands_over_when_a_skill_never_stops_asking(play, monkeypatch):
    shown = []
    monkeypatch.setattr("autoplay.games.tos.farm.show_emulator", lambda: shown.append(1))
    monkeypatch.setattr(FarmTool, "pause", lambda self: setattr(self, "quit", True), raising=False)
    play(Profile("test", "terry", skills=(Skill("terry", slot=3, element_circle=("water",)),)),
         None, *[ELEMENT_CIRCLE] * 20, ready=[(3, "terry")])
    assert shown == [1]


def test_uses_the_skill_again_when_it_does_not_ask_for_runes(play):
    profile = Profile("test", "terry", skills=(Skill("terry", slot=3, tap_runes=((0, 0),)),))
    _, tool = play(profile, None, None, TAP_RUNES, None, ready=[(3, "terry")])
    near(tool.clicks, [(525, 695), (525, 695), (75, 845)])


@pytest.mark.parametrize("screen", [ELEMENT_CIRCLE, TAP_RUNES])
def test_leaves_runes_alone_when_it_used_no_skill(play, screen):
    profile = Profile("test", "terry", skills=(Skill("terry", slot=3, element_circle=("water",)),))
    _, tool = play(profile, screen, screen)
    assert tool.clicks == []


@pytest.mark.parametrize("arguments, message", [
    ({"element_circle": ("wood",)}, "unknown rune"),
    ({"tap_runes": ((75, 845),)}, "a column from 0 to 5"),
    ({"element_circle": ("water",), "taps": ((1, 2),)}, "only one of"),
])
def test_wrong_settings_for_what_follows_a_skill(arguments, message):
    with pytest.raises(ValueError, match=message):
        Skill("terry", **arguments)


def test_skill_is_a_card_or_a_move():
    for arguments in ({}, {"card": "terry", "move": ((0, 0), (0, 1))}):
        with pytest.raises(ValueError, match="either a card or a move"):
            Skill(**arguments)


def test_choose_must_be_a_position_in_the_menu():
    with pytest.raises(ValueError, match="choose must be"):
        Skill("terry", slot=0, choose="left")


def test_moriarty_plays_the_opening_then_hands_over(play, monkeypatch):
    shown = []
    monkeypatch.setattr("autoplay.games.tos.farm.show_emulator", lambda: shown.append(1))
    monkeypatch.setattr(FarmTool, "pause", lambda self: setattr(self, "quit", True), raising=False)
    # chrono on the board, moved to the leader, then the first skill, then nothing is ready
    farm, tool = play(MORIARTY, "tos/battle_moriarty_chrono.png", BATTLE, BATTLE, SKILL_MENU, *[BATTLE] * 7,
                      ready=[(4, "第七王子‧ 洛伊德")])
    route = [farm.analyzer.grid_to_coords(pos) for pos in ((4, 0), (3, 0), (2, 0), (1, 0), (0, 0), (0, -1))]
    assert tool.clicks == [("move", *route), (675, 695), (450, 606), (280, 1196), *[(450, 670)] * 3]
    assert shown == [1]
    assert len(tool.screens) == 2


@pytest.fixture
def card_analyzer():
    from autoplay.config import config
    if not config.tos_card_dir.is_dir():
        pytest.skip(f"card images not found in {config.tos_card_dir}")
    analyzer = CardScreenAnalyzer((900, 1600), dont_load_templates=True)
    analyzer.load_cards(["terry"])
    return analyzer


@pytest.mark.card_images
def test_coleader_is_found_by_card(load_image, card_analyzer):
    # The last screen shows terry too, as the leader: start the battle instead of tapping him
    tool = FarmTool(map(load_image, [COLEADER_LIST, CONFIRM_COLEADER, PREPARE_NEW_UI]))
    Farm(tool, load_profile(TERRY), card_analyzer, sleep=lambda seconds: None).run()
    assert tool.clicks == [(101, 775), (564, 1068), (740, 1512)]


@pytest.mark.parametrize("profile, row", [(GUILD, (450, 832)), (TERRY, (450, 688))])
def test_potion_is_chosen_then_confirmed(play, profile, row):
    farm, tool = play(profile, NO_STAMINA, NO_STAMINA)
    assert tool.clicks == [row, (280, 1374)]
    assert farm.potions_used == 1


def test_never_uses_more_potions_than_allowed(play):
    farm, tool = play(TERRY, *[NO_STAMINA] * 4, max_potions=1)
    assert len(tool.clicks) == 2
    assert len(tool.screens) == 1


@pytest.mark.card_images
def test_loads_only_the_cards_it_needs(card_analyzer):
    assert card_analyzer.template_safezone_cache.keys() == {2771}
    with pytest.raises(ValueError, match="Unknown card"):
        card_analyzer.load_cards(["nobody"])


# ---- Finding a co-leader ----
OPEN_FILTER, SET_FILTER, PAGE, BACK = (829, 72), [(760, 76), (450, 619), (450, 809), (838, 76)], ("swipe", 1050), (89, 70)


def near(clicks, expected):
    """Compare taps, which may be a pixel off because screenshots are searched at half size."""
    assert len(clicks) == len(expected), clicks
    for click, target in zip(clicks, expected):
        same = click == target if "swipe" in target else max(abs(a - b) for a, b in zip(click, target)) <= 2
        assert same, clicks
    return True


@pytest.mark.parametrize("screen", [FILTER, FILTER_ON])
@pytest.mark.parametrize("index, name", list(enumerate(COLEADER_FILTERS)))
def test_filter_icons(load_image, screen, index, name):
    """Every icon is found at its own place, also while another filter is on and this one is dimmed."""
    from autoplay.core.templates import load_templates
    tool = FarmTool()
    tool.set_screen(load_image(screen))
    assert tool.find_template_from_screen(load_templates(ASSET_DIR, 0.5)[f"filter_{name}"])
    column, y = (index, 619) if index < 5 else (index - 5, 809)
    near([tool.get_found_pos_unscaled()], [(74 + 94 * column, y)])


@pytest.mark.parametrize("filter_screen", [FILTER, FILTER_ON])
def test_filters_the_list_then_scrolls_then_gives_up(play, filter_screen):
    search = [COLEADERS, filter_screen, COLEADERS, COLEADERS, COLEADERS]
    farm, tool = play(SLIFER, *([PREPARE_SLIFER] + search) * 3, None)
    taps = [OPEN_FILTER, *SET_FILTER, PAGE, PAGE]
    near(tool.clicks, [(804, 440), *taps, BACK, (804, 440), *taps, BACK, (804, 440), *taps])
    assert len(tool.screens) == 1       # stopped by itself


def test_scrolls_without_a_filter(play):
    _, tool = play(SLIFER, COLEADERS, COLEADERS, coleader_filter=())
    assert tool.clicks == [PAGE, PAGE]


def test_unknown_filter():
    with pytest.raises(ValueError, match="unknown coleader_filter wind"):
        Profile("test", "terry", coleader_filter=("wind",))


# ---- The team before a battle ----
@pytest.mark.parametrize("screen", [PREPARE_SLIFER, PREPARE])
@pytest.mark.parametrize("missing", [SLIFER_CARD, OBELISK, BLUE_EYES, GANDORA])
def test_never_starts_with_the_wrong_team(play, screen, missing):
    farm, tool = play(SLIFER, *[screen] * 5, missing=[missing])
    assert tool.clicks == []
    assert len(tool.screens) == 2


def test_looks_again_before_calling_the_team_wrong(play, monkeypatch):
    looks = iter([False, False])
    monkeypatch.setattr(FakeAnalyzer, "is_card_in_prepared_team", lambda *args: next(looks, True))
    _, tool = play(TERRY, *[PREPARE] * 3)
    assert START in tool.clicks


@pytest.fixture
def real_farm(load_image):
    def real_farm(profile, *screens, **overrides):
        tool = FarmTool(map(load_image, screens))
        profile = replace(load_profile(profile), **overrides)
        analyzer = CardScreenAnalyzer((900, 1600), dont_load_templates=True)
        try:
            analyzer.load_cards({name for name in (profile.leader, profile.coleader, *(s.card for s in profile.skills),
                                          profile.unlock.card if profile.unlock else "") if name})
        except FileNotFoundError as error:
            pytest.skip(str(error))
        return Farm(tool, profile, analyzer, sleep=lambda seconds: None), tool
    return real_farm


@pytest.mark.card_images
@pytest.mark.parametrize("profile, screen, missing", [
    (SLIFER, "tos/raid_prepare_slifer_keith.png", []),
    (SLIFER, PREPARE_SLIFER, ["盜賊基斯&左輪手槍龍 at position 3"]),        # taken before he joined the team
    (SLIFER, PREPARE_WRONG_TEAM, [f"leader {SLIFER_CARD}", "盜賊基斯&左輪手槍龍 at position 3",
                                  f"{SLIFER_CARD} (0 of 1)", f"{OBELISK} (0 of 1)",
                                  f"{BLUE_EYES} (0 of 1)", f"{GANDORA} (0 of 1)"]),
    (MORIARTY, PREPARE, []),
    (TERRY, NO_COLEADER, []),
    (TERRY, NO_COLEADER_OLD_UI, []),
    (TERRY, PREPARE_NEW_UI, []),
    (TERRY, PREPARE, ["terry at position 0", "co-leader terry"]),
])
def test_team_on_real_screens(real_farm, load_image, profile, screen, missing):
    farm, tool = real_farm(profile)
    tool.set_screen(load_image(screen))
    farm.analyzer.set_screen(tool.original_screen)
    assert farm._missing_from_team() == missing


@pytest.mark.card_images
def test_finds_the_slifer_coleader_with_the_filter(real_farm):
    farm, tool = real_farm(SLIFER, PREPARE_SLIFER, COLEADERS, FILTER, COLEADERS_FILTERED, unlock=None)
    farm.run()
    near(tool.clicks[:-1], [(804, 440), OPEN_FILTER, *SET_FILTER])
    x, y = tool.clicks[-1]
    assert x == 101 and 140 < y < 1430


# ---- Skills locked by an enemy ----
KEITH = "盜賊基斯&左輪手槍龍"
KEITH_TAP = (525, 695)


@pytest.mark.parametrize("choose, menu, taps", [
    ("", (), [KEITH_TAP]),                      # how he works; one tap was enough on 2026-12-27
    ("top", (SKILL_MENU,), [KEITH_TAP, (450, 606), (280, 1196)]),
    ("top", (NO_STAMINA,), [KEITH_TAP]),        # not a skill menu: never confirm it
])
def test_taps_the_unlock_card_until_the_skills_are_free(play, choose, menu, taps):
    profile = Profile("test", "terry", skills=(Skill("terry", slot=0),), unlock=Skill(KEITH, slot=3, choose=choose))
    farm, tool = play(profile, LOCKED, *menu, LOCKED_NO_BADGE, *menu, BATTLE, BATTLE, BATTLE,
                      ready=[(0, "terry")], cooldown=["terry"])
    near(tool.clicks, [*taps, *taps, (75, 695)])        # then goes on with the first skill


def test_locked_skills_are_left_alone_without_an_unlock_card(play):
    _, tool = play(Profile("test", "terry", skills=(Skill("terry", slot=0),)), LOCKED, LOCKED)
    assert tool.clicks == []


def test_unlock_card_must_be_in_the_team(play):
    profile = Profile("test", "terry", unlock=Skill(KEITH, slot=3))
    _, tool = play(profile, *[PREPARE] * 5, missing=[KEITH])
    assert tool.clicks == []
    assert len(tool.screens) == 2


def test_unlock_needs_a_slot(tmp_path):
    with pytest.raises(ValueError, match="unlock needs a card and a slot"):
        Profile("test", "terry", unlock=Skill(KEITH))
    (tmp_path / "locked.toml").write_text(f'coleader = "terry"\n[unlock]\ncard = "{KEITH}"\nslot = 3', encoding="utf-8")
    assert load_profile("locked", tmp_path).unlock == Skill(KEITH, slot=3)


# ---- A raid that was not finished ----
UNFINISHED_HOME = "tos/raid_home_unfinished.png"
UNFINISHED_READY = "tos/raid_unfinished_ready.png"
UNFINISHED_WAITING = "tos/raid_unfinished_waiting.jpg"


def test_challenges_an_unfinished_raid(play):
    _, tool = play(SLIFER, UNFINISHED_HOME, UNFINISHED_READY)
    near(tool.clicks[1:], [(279, 1019)])
    assert abs(tool.clicks[0][1] - 1064) <= 4       # the row of the raid


def test_waits_until_an_unfinished_raid_opens_again(load_image):
    now = [0.0]
    screens = [UNFINISHED_WAITING, *[UNFINISHED_HOME] * 5, "tos/route_events.png", UNFINISHED_HOME]
    tool = FarmTool(map(load_image, screens))
    farm = Farm(tool, load_profile(SLIFER), FakeAnalyzer(), sleep=lambda seconds: None, clock=lambda: now[0])
    farm.runner.step()
    near(tool.clicks, [(616, 1062)])
    for now[0] in (1, 100, 239):
        farm.runner.step()
    assert len(tool.clicks) == 1
    now[0] = 241
    for _ in range(4):
        farm.runner.step()
    # Back, once more because nothing happened, then the raids on the list of events, and only then the raid
    near(tool.clicks[1:4], [(89, 245), (89, 245), (441, 614)])
    assert abs(tool.clicks[4][1] - 1064) <= 4
    assert len(tool.clicks) == 5


def test_looks_every_ten_seconds_after_the_wait_and_then_asks_the_user(load_image, monkeypatch):
    now, shown, looks = [0.0], [], []
    monkeypatch.setattr("autoplay.games.tos.farm.show_emulator", lambda: shown.append(now[0]))
    monkeypatch.setattr(FarmTool, "pause", lambda self: None, raising=False)
    tool = FarmTool()
    farm = Farm(tool, load_profile(SLIFER), FakeAnalyzer(), sleep=lambda seconds: None, clock=lambda: now[0])
    tool.set_screen(load_image(UNFINISHED_WAITING))
    while not shown:
        assert tool.find_template_from_screen(farm.templates["raid_challenge"])
        looks.append(now[0])
        farm._challenge_raid()
        assert farm.raid_outdated
        now[0] = max(now[0], farm.raid_retry_at)
    assert looks[:4] == [0, 240, 250, 260]
    assert shown == [600]

    tool.set_screen(load_image(UNFINISHED_READY))       # open again: the next wait starts from the beginning
    farm.raid_wait_started = 0.0
    assert tool.find_template_from_screen(farm.templates["raid_challenge"])
    farm._challenge_raid()
    assert farm.raid_wait_started is None


@pytest.mark.parametrize("screen", [RAID_HOME, RAID_CREATE, PREPARE_SLIFER, NO_STAMINA, "tos/raid_rewards_full.png"])
def test_other_screens_are_not_an_unfinished_raid(load_image, screen):
    tool = FarmTool()
    farm = Farm(tool, load_profile(SLIFER), FakeAnalyzer())
    tool.set_screen(load_image(screen))
    assert not tool.find_template_from_screen(farm.templates["raid_challenge"])


def test_pauses_when_the_bag_is_full(play, monkeypatch):
    shown = []
    monkeypatch.setattr("autoplay.games.tos.farm.show_emulator", lambda: shown.append(1))
    monkeypatch.setattr(FarmTool, "pause", lambda self: setattr(self, "quit", True), raising=False)
    _, tool = play(SLIFER, "tos/raid_bag_full.png", None)
    assert shown == [1]
    assert tool.clicks == []        # its confirm button leads to the shop
    assert len(tool.screens) == 1


# ---- General rules ----
@pytest.mark.parametrize("profile", available_profiles())
@pytest.mark.parametrize("screen, y", [("tos/connection_lost.png", 860), ("tos/download_failed.png", 889)])
def test_every_profile_retries_a_lost_connection_without_a_limit(play, profile, screen, y):
    _, tool = play(profile, *[screen] * 12)
    near(tool.clicks, [(451, y)] * 12)


@pytest.mark.parametrize("profile", available_profiles())
def test_every_profile_continues_an_unfinished_battle(play, profile):
    _, tool = play(profile, "tos/unfinished_battle.png")
    near(tool.clicks, [(281, 972)])         # the button on the right gives the battle up


@pytest.mark.parametrize("profile", available_profiles())
@pytest.mark.parametrize("screen", ["no_revive", "can_revive", "leave"])      # two levels, with other backgrounds
def test_every_profile_hands_over_when_the_team_dies(play, profile, screen, monkeypatch):
    shown = []
    monkeypatch.setattr("autoplay.games.tos.farm.show_emulator", lambda: shown.append(1))
    monkeypatch.setattr(FarmTool, "pause", lambda self: setattr(self, "quit", True), raising=False)
    _, tool = play(profile, *[f"tos/game_over_{screen}.png"] * 2)
    assert shown == [1]
    assert tool.clicks == []


@pytest.mark.parametrize("profile", [RAID, MORIARTY, SLIFER])
def test_leaves_a_lost_raid_and_waits(play, profile):
    farm, tool = play(profile, PREPARE, "tos/game_over_raid.png", "tos/raid_defeated.png",
                      UNFINISHED_HOME, UNFINISHED_WAITING)
    near([tool.clicks[1], tool.clicks[2], tool.clicks[4]], [(451, 861), (152, 1463), (616, 1062)])
    assert farm.plays == 1                          # it cost spirit as well
    assert farm.raid_retry_at > farm.clock()


def test_hands_over_after_losing_three_raids_in_a_row(play, monkeypatch):
    shown = []
    monkeypatch.setattr("autoplay.games.tos.farm.show_emulator", lambda: shown.append(1))
    monkeypatch.setattr(FarmTool, "pause", lambda self: None, raising=False)
    farm, tool = play(SLIFER, *[PREPARE, "tos/game_over_raid.png", "tos/raid_defeated.png"] * 2,
                      PREPARE, "tos/game_over_raid.png")
    assert shown == [1]
    assert len(tool.clicks) == 7                    # the last window is left to the user
    assert farm.plays == 2


def test_stops_after_the_last_play_even_when_it_is_lost(play):
    farm, tool = play(SLIFER, PREPARE, "tos/game_over_raid.png", "tos/raid_defeated.png", PREPARE, max_plays=1)
    assert farm.plays == 1
    assert len(tool.clicks) == 2


def test_other_screens_are_not_game_over(load_image):
    tool = FarmTool()
    farm = Farm(tool, load_profile(SLIFER), FakeAnalyzer())
    for path in sorted((FIXTURES / "tos").iterdir()):
        tool.set_screen(load_image(f"tos/{path.name}"))
        assert farm._team_died() == path.name.startswith("game_over"), path.name


def test_other_screens_have_no_unfinished_battle(load_image):
    tool = FarmTool()
    farm = Farm(tool, load_profile(SLIFER), FakeAnalyzer())
    found = []
    for path in sorted((FIXTURES / "tos").iterdir()):
        tool.set_screen(load_image(f"tos/{path.name}"))
        if tool.find_template_from_screen(farm.templates["unfinished_battle_continue"]):
            found.append(path.name)
    assert found == ["unfinished_battle.png"]


@pytest.mark.parametrize("profile", [RAID, MORIARTY, SLIFER])
def test_goes_from_the_main_screen_to_the_raids(play, profile):
    for home in ("home", "home_event"):         # the picture of an event may cover the castle
        _, tool = play(profile, *(f"tos/route_{name}.png" for name in (home, "ruins", "events")))
        near(tool.clicks, [(106, 690), (342, 425), (441, 614)])


def test_finds_the_raids_when_they_are_second_on_the_list(load_image):
    screen = load_image("tos/route_events.png").copy()
    first, second = screen[500:800].copy(), screen[824:1124].copy()
    screen[500:800], screen[824:1124] = second, first
    tool = FarmTool([screen])
    Farm(tool, load_profile(SLIFER), FakeAnalyzer(), sleep=lambda seconds: None).run()
    near(tool.clicks, [(441, 614 + 324)])


def test_route_rules_only_match_their_own_screen(load_image):
    tool = FarmTool()
    farm = Farm(tool, load_profile(SLIFER), FakeAnalyzer())
    own = {"route_home": ["route_castle", "route_raid_sign"], "route_home_event": ["route_raid_sign"], "route_ruins": ["route_events_tab"], "route_events": ["route_raid"]}
    for path in sorted((FIXTURES / "tos").iterdir()):
        tool.set_screen(load_image(f"tos/{path.name}"))
        found = [name for name in ("route_castle", "route_raid_sign", "route_events_tab", "route_raid")
                 if tool.find_template_from_screen(farm.templates[name])]
        assert found == own.get(path.stem, []), path.name


# In the order of the game. The X of the monthly pack does nothing while the sign-in reward is about to appear
LOGIN = [
    ("new_information", (451, 888)),        # not always shown
    ("event_notice", (828, 47)),
    ("event_list", (828, 66)),
    ("reward", (451, 1138)),
    ("monthly_pack", (840, 56)),
    ("sign_in_reward", (451, 968)),
    ("monthly_pack", (840, 56)),
    ("bonus_stage", (866, 522)),            # not always shown
]


@pytest.mark.parametrize("profile", available_profiles())
@pytest.mark.parametrize("steps", [LOGIN, LOGIN[1:-1]], ids=["all", "without optional"])
def test_every_profile_gets_through_the_first_login_of_a_day(play, profile, steps):
    _, tool = play(profile, *(f"tos/login_{name}.png" for name, _ in steps))
    near(tool.clicks, [position for _, position in steps])


def test_login_rules_only_match_login_screens(load_image):
    tool = FarmTool()
    farm = Farm(tool, load_profile(SLIFER), FakeAnalyzer())
    for path in sorted((FIXTURES / "tos").iterdir()):
        tool.set_screen(load_image(f"tos/{path.name}"))
        found = [name for name in (*LOGIN_WINDOWS, *LOGIN_PAGES) if tool.find_template_from_screen(farm.templates[name])]
        assert found == ([path.stem] if path.stem.startswith("login_") else []), path.name


@pytest.mark.parametrize("screen", [BATTLE, PREPARE, RAID_HOME, UNFINISHED_READY, UNFINISHED_WAITING, NO_STAMINA,
                                    "tos/raid_bag_full.png", "tos/raid_rewards_full.png", SKILL_MENU])
def test_other_screens_do_not_need_a_retry(load_image, screen):
    tool = FarmTool()
    farm = Farm(tool, load_profile(SLIFER), FakeAnalyzer())
    tool.set_screen(load_image(screen))
    assert not tool.find_template_from_screen(farm.templates["connection_retry"])
