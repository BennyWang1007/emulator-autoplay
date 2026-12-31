"""Play the same level again and again: pick a co-leader, fight, recover stamina, repeat."""
import time
from collections.abc import Callable

import cv2
from cv2.typing import MatLike

from autoplay.core.logger import Logger
from autoplay.core.runner import GameRunner, Rule
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import Template, load_templates
from autoplay.games.tos import ASSET_DIR
from autoplay.games.tos.analyzer import CardScreenAnalyzer
from autoplay.games.tos.profile import Profile, Skill

# The button moves with the level and game version, so accept every known position
START_BUTTONS = ("confirm_to_battle", "confirm_to_battle_high", "confirm_to_battle_wide", "confirm_to_battle_low")
EMPTY_COLEADER_SLOTS = ("is_empty_coleader1", "is_empty_coleader2", "is_empty_coleader3", "is_empty_coleader_new")
POPUPS = ("stamina_recovered", "spirit_recovered", "level_up", "first_level_clear", "skill_lv_up")

# The first login of a day shows these, some of them only sometimes: windows to confirm, and pages with an X to close.
# They also appear after a battle that was continued because the game was closed in the middle of it, won or lost.
LOGIN_WINDOWS = ("login_new_information", "login_reward", "login_sign_in_reward")
LOGIN_PAGES = {
    "login_event_notice": (828, 47),
    "login_event_list": (828, 66),
    "login_monthly_pack": (840, 56),        # never its other button, which spends magic stones
    "login_bonus_stage": (866, 522),
}

CASTLE = (106, 690)         # opens the ruins, where the raids are

MENU_CENTRE_X = 450
BACK_BUTTON = (89, 245)
RAID_WINDOW_BACK_X = 616
# An unfinished raid opens again after 3 minutes, or when somebody else is done with it
RAID_RETRY_SECONDS = 240
RAID_REFRESH_SECONDS = 10   # after that, look this often
RAID_WAIT_LIMIT = 600       # ... and ask the user when it is still closed this long after the first look
RAID_DEFEATS = 3            # how many times in a row to lose a raid before asking the user
CANCEL_BUTTON_X = 616       # in a skill menu, next to the confirm button
# Where the runes are in the circle (元素法陣) that some skills open
CIRCLE_RUNES = {"water": (449, 409), "fire": (782, 645), "light": (653, 1035),
                "dark": (245, 1035), "earth": (115, 645), "heart": (449, 752)}
HIDDEN_LOOKS = 5            # how often to look again for a card that something covers for a moment
MAX_PICKS = 12              # no skill asks for this many runes

STUCK_SCREENS = 5

COLEADER_LIST_BACK = (89, 70)
# One page of the co-leader list; the last row stays visible as the first
COLEADER_PAGE = (450, 1350, 450, 300)
COLEADER_PAGES = 2          # how many pages to scroll down before giving up on the list
COLEADER_SEARCHES = 3       # how many times to open the list before giving up
WRONG_TEAM_SCREENS = 3      # look again in case the screen was still moving


class Farm:
    def __init__(
        self,
        tool: ScriptTool,
        profile: Profile,
        analyzer: CardScreenAnalyzer | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.tool = tool
        self.profile = profile
        self.sleep = sleep
        self.clock = clock
        self.raid_retry_at = 0.0
        self.raid_wait_started: float | None = None
        self.raid_outdated = False      # the raid screen still shows the state from before the wait
        self.logger = Logger("tos")
        self.templates = load_templates(ASSET_DIR, tool.scale_factor)
        if analyzer is None:
            analyzer = CardScreenAnalyzer(tool.get_screen_size(), dont_load_templates=True)
            analyzer.load_cards({name for name in (profile.leader, profile.coleader, *(skill.card for skill in self._all_skills())) if name})
        self.analyzer = analyzer

        self.plays = 0
        self.potions_used = 0
        self.defeats = 0        # raids lost in a row
        self.missing: list[str] = []    # what the team lacked when it stopped because of that
        self.needs_user = ""    # why it paused, when only the user can go on
        self._new_battle(started=False)

        self.runner = GameRunner(
            tool, self._build_rules(), on_screen=lambda: analyzer.set_screen(tool.original_screen), sleep=sleep
        )

    def _new_battle(self, started: bool) -> None:
        self.battle_started = started   # a battle was started and not counted yet
        self.seen_battle = False        # ... and its battle screen was seen
        self.lost = False               # ... and it was lost
        self.next_skill = 0
        self.picking = False            # the last skill was used, and still has to ask for runes
        self.card_slots: dict[str, list[int]] = {}
        self.unseen = 0                 # how often in a row the card of the next skill was not where it was before
        self.chrono_moved = False
        self.stuck_screens = 0
        self.coleader_searches = 0
        self.wrong_team_screens = 0
        self._new_coleader_search()

    def _new_coleader_search(self) -> None:
        self.coleaders_filtered = False
        self.coleader_pages = 0

    def run(self) -> None:
        self.logger.info(f"Start {self.profile.name}: {self.profile.max_plays} plays, "
                         f"at most {self.profile.max_potions} potions")
        self.runner.run()
        self.logger.info(f"Finished {self.plays} plays, used {self.potions_used} potions")

    def _build_rules(self) -> list[Rule]:
        """In order of priority: only the first rule that matches a screenshot is used."""
        profile = self.profile
        in_battle = self._find("health_bar_icon")
        rules = self._general_rules()
        if profile.rune_move:
            rules.append(Rule("move runes", in_battle, self._move_runes))
        if profile.chrono_to_leader:
            rules.append(Rule("move chrono", in_battle, self._move_chrono, wait=1, when=lambda: not self.chrono_moved))
        # What may follow a skill. Before the skills, because until this is done, the last one is not
        rules += [
            Rule("skill: tap runes", self._tapping_runes, self._pick_runes, wait=0, when=lambda: self.picking),
            Rule("skill: element circle", self._in_element_circle, self._pick_runes, wait=0, when=lambda: self.picking),
        ]
        if profile.unlock:
            rules.append(Rule("unlock skills", self._skills_locked, self._unlock_skills, wait=0))
        if profile.skills:
            rules.append(Rule("use skill", self._skill_ready, self._use_skill, wait=0))
        if profile.pause_when_stuck:
            rules.append(Rule("no skill ready", in_battle, self._no_skill_ready, wait=1))
        if profile.level_names:
            rules += [
                Rule("wait for raid", lambda: True, lambda: None, wait=2, when=lambda: self.clock() < self.raid_retry_at),
                # The game only looks up the state of the raids when their screen is opened, so leave it and come back
                Rule("refresh raids", self._find(*profile.level_names), lambda: self.tool.click_unscaled(*BACK_BUTTON), wait=2,
                     when=lambda: self.raid_outdated),
                Rule("unfinished raid", self._find("raid_challenge"), self._challenge_raid, wait=1.5),
                # Its confirm button leads to the shop, and only the user can decide which cards to sell
                Rule("bag full", self._find("raid_bag_full"), lambda: self._hand_over("The bag is full")),
                Rule("go to rewards", self._find("raid_go_to_rewards"), wait=1),
                Rule("rewards received", self._rewards_received, self.tool.click_found, wait=1),
                Rule("leave rewards", self._find("raid_no_rewards"), lambda: self.tool.click_unscaled(*BACK_BUTTON)),
                # Before entering a level: every reward in the list carries the name of its level
                Rule("claim all rewards", self._find("raid_claim_all"), wait=2),
                Rule("enter level", self._find(*profile.level_names)),
            ]
        rules += [
            Rule("confirm co-leader", self._find("confirm_coleader"), wait=1.5),
            Rule("wrong team", self._wrong_team, self._stop_wrong_team, wait=1),
            Rule("empty co-leader", self._find(*EMPTY_COLEADER_SLOTS), self._open_coleader_list, wait=1.5),
            # Before choosing a co-leader: this screen also shows the leader, who may be the same card
            Rule("start battle", self._find(*START_BUTTONS), self._start_battle, wait=profile.battle_start_wait),
            Rule("choose co-leader", self._coleader_listed, self._choose_coleader),
            Rule("set co-leader filter", self._find("filter_reset"), self._set_coleader_filter, wait=2,
                 when=lambda: bool(profile.coleader_filter)),
            Rule("search co-leader", self._find("coleader_filter_button"), self._search_coleader, wait=2),
            Rule("use potion", self._find(*profile.potions), self._use_potion),
            Rule("play again", self._find("play_again"), self._leave_battle, wait=1),
        ]
        if profile.level_names:
            rules += [
                Rule("back to menu", self._find("back_to_menu"), self._leave_battle),
                # From the main screen, where the game starts, to the raids
                Rule("go to ruins", self._find("route_castle", "route_raid_sign"), lambda: self.tool.click_unscaled(*CASTLE), wait=2),
                Rule("go to events", self._find("route_events_tab"), wait=2),
                Rule("go to raids", self._find("route_raid"), self._open_raids, wait=2),
            ]
        return rules

    def _general_rules(self) -> list[Rule]:
        """Windows that may appear at any time, whatever the profile. They cover the rest, so they come first."""
        return [
            # The server may need many tries, so there is no limit
            Rule("retry connection", self._find("connection_retry"), wait=3),
            # Shown when the game starts again in the middle of a battle
            Rule("continue unfinished battle", self._find("unfinished_battle_continue"), wait=3),
            # Before the rule for other levels. The raid is entered again by the rules for an unfinished one
            Rule("raid lost", self._raid_lost, self._leave_lost_raid, wait=2, when=lambda: bool(self.profile.level_names)),
            # Never tap here: some levels offer to revive the team with a magic stone
            Rule("game over", self._team_died, lambda: self._hand_over("The team died")),
            Rule("close popup", self._find(*POPUPS)),
            *self._login_rules(),
        ]

    def _login_rules(self) -> list[Rule]:
        """The first login of a day. Each window has its own rule, so it does not matter which ones appear."""
        def close(position: tuple[int, int]) -> Callable[[], None]:
            return lambda: self.tool.click_unscaled(*position)

        return [
            *(Rule(name, self._login_window(name), self.tool.click_found, wait=2) for name in LOGIN_WINDOWS),
            *(Rule(name, self._find(name), close(position), wait=2) for name, position in LOGIN_PAGES.items()),
        ]

    def _login_window(self, name: str) -> Callable[[], bool]:
        """Whether the window is shown; its confirm button is then the last thing that was found."""
        return lambda: (self.tool.find_template_from_screen(self.templates[name])
                        and self.tool.find_template_from_screen(self.templates["login_confirm"]))

    def _team_died(self) -> bool:
        """The red words GAME OVER are shown. The level stays visible behind them, so compare only what is red."""
        template = self.templates["game_over"]
        assert isinstance(template, Template)
        return self.tool.find_image_center(redness(self.tool.screen), template.template, scan_area=template.scan_area)

    def _find(self, *names: str) -> list:
        return [self.templates[name] for name in names]

    def _find_confirm_button(self) -> tuple[int, int] | None:
        """Look at the screen again for the confirm button of a menu that was just opened."""
        self.tool.screencap()
        if self.tool.find_template_from_screen(self.templates["confirm_use_potion"]):
            return self.tool.get_found_pos_unscaled()
        return None

    # ---- Battle ----
    def _move_runes(self) -> None:
        self.seen_battle = True
        route = [self.analyzer.grid_to_coords(position) for position in self.profile.rune_move]
        self.tool.move_route(route, max_offset=5)

    def _move_chrono(self) -> None:
        self.seen_battle = True
        if self.tool.find_template_from_screen(self.templates["chrono_in_moriaty"]):
            self.chrono_moved = True
            return
        found, position = self.analyzer.test_chrono_icon()
        if found:
            self.tool.move_route(self.analyzer.gen_simple_route(position, (0, -1)), max_offset=5)

    def _slot_of(self, skill: Skill) -> int | None:
        """Position of the skill's card, or None while it is not on the screen."""
        if skill.slot is not None:
            return skill.slot
        # Remembered for the whole battle, so copies keep their number when a card changes its looks
        if skill.card not in self.card_slots and not self._find_card(skill.card):
            return None
        return self.card_slots[skill.card][skill.copy - 1]

    def _find_card(self, card: str) -> bool:
        """Remember where all copies of the card are; False, and nothing changes, while some cannot be seen."""
        card_id = self.analyzer.name_to_id(card)
        slots = [slot for slot in range(6) if self.analyzer.test_position_and_avail(slot, card_id)[0]]
        if len(slots) < max(skill.copy for skill in self.profile.skills if skill.card == card):
            return False
        self.card_slots[card] = slots
        return True

    def _skill_ready(self) -> bool:
        skill = self.profile.skills[self.next_skill]
        if skill.move:
            return self.tool.find_template_from_screen(self.templates["health_bar_icon"])
        slot = self._slot_of(skill)
        card_id = self.analyzer.name_to_id(skill.card)
        if slot is None:
            return False
        found, ready = self.analyzer.test_position_and_avail(slot, card_id)
        self.unseen = 0 if found else self.unseen + 1
        # When cards merge, the others move. A light may also hide a card for a moment, so do not look at once
        if self.unseen >= HIDDEN_LOOKS and skill.slot is None and self._find_card(skill.card):
            slot = self.card_slots[skill.card][skill.copy - 1]
            found, ready = self.analyzer.test_position_and_avail(slot, card_id)
            self.unseen = 0
        if not (found and ready):
            return False
        # Cards with a double skill show one icon for each skill that is ready
        icons = self.analyzer.test_double_skill_avail(slot)
        if skill.choose and any(icons):
            return icons[1 if skill.choose == "bottom" else 0]
        return True

    def _use_skill(self) -> None:
        skill = self.profile.skills[self.next_skill]
        if skill.move:
            self.tool.move_route([self.analyzer.grid_to_coords(position) for position in skill.move], max_offset=5)
            self.sleep(skill.wait)
            self._skill_done()
            return
        slot = self._slot_of(skill)
        assert slot is not None
        if skill.toggle and self.analyzer.is_skill_on(slot):
            self._skill_done()      # tapping would switch it off
            return
        self.tool.click_unscaled(*self.analyzer.grid_to_coords((slot, -1)))
        if skill.choose:
            self.sleep(1.5)
            if not self._choose_in_menu(skill.choose):
                self.logger.warning(f"Could not choose {skill.choose!r} for {skill.card}, trying again")
                return
        if skill.tap_runes or skill.element_circle:
            # The rules for these go on from here. If the skill does not ask for runes, it is simply used again
            self.picking = True
            self.sleep(2)
            return
        if skill.taps:
            self.sleep(2)
            for x, y in skill.taps:
                self.tool.click_unscaled(x, y)
                self.sleep(0.5)
        self.sleep(skill.wait)
        if not skill.choose:
            if not self._skill_started(skill, slot):
                self.logger.warning(f"The skill of {skill.card} did not start, trying again")
                return
        self._skill_done()

    def _skill_started(self, skill: Skill, slot: int) -> bool:
        """A card that cannot be seen tells nothing, so look again before believing that its skill was used."""
        for _ in range(HIDDEN_LOOKS):
            self.tool.screencap()
            self.analyzer.set_screen(self.tool.original_screen)
            if skill.toggle:
                return self.analyzer.is_skill_on(slot)
            found, ready = self.analyzer.test_position_and_avail(slot, self.analyzer.name_to_id(skill.card))
            if found:
                return not ready
            if self.tool.quit:
                break
            self.sleep(0.3)
        return True     # it may have another picture now, or the battle is over

    def _tapping_runes(self) -> bool:
        self.analyzer.set_screen(self.tool.original_screen)
        return bool(self.profile.skills[self.next_skill].tap_runes) and self.analyzer.is_tapping_runes()

    def _in_element_circle(self) -> bool:
        return (bool(self.profile.skills[self.next_skill].element_circle)
                and self.tool.find_template_from_screen(self.templates["element_circle"]))

    def _pick_runes(self) -> None:
        """Pick one rune after another until the skill no longer asks, which tells how many it wants."""
        skill = self.profile.skills[self.next_skill]
        runes = [CIRCLE_RUNES[rune] for rune in skill.element_circle] or list(map(self.analyzer.grid_to_coords, skill.tap_runes))
        for picked in range(1, MAX_PICKS + 1):
            self.tool.click_unscaled(*runes[min(picked, len(runes)) - 1])
            # Once the circle is gone, a tap would hit the cards behind it. So give it time to close after the last one
            self.sleep(0.5 if picked < len(runes) else 1.5)
            self.tool.screencap()
            if not self._tapping_runes() and not self._in_element_circle():
                break
        else:
            self._hand_over(f"{skill.card} still asks for runes")
            return
        if picked != len(runes):
            self.logger.warning(f"{skill.card} took {picked} runes, but the profile has {len(runes)}")
        self.sleep(skill.wait)
        self.picking = False
        self._skill_done()

    def _choose_in_menu(self, choose: str) -> bool:
        """Pick a box of the skill menu and confirm it; False if no menu is open, or it has no such box."""
        confirm = self._find_confirm_button()
        # Any other window may offer to spend something, such as reviving with a magic stone
        self.analyzer.set_screen(self.tool.original_screen)
        boxes = self.analyzer.find_skill_boxes()
        if confirm is None or not boxes:
            return False
        if choose == "middle" and len(boxes) != 3:
            self.tool.click_unscaled(CANCEL_BUTTON_X, confirm[1])
            return False
        self.tool.click_unscaled(MENU_CENTRE_X, boxes[{"top": 0, "middle": 1, "bottom": -1}[choose]])
        self.sleep(0.5)
        self.tool.click_unscaled(*confirm)
        return True

    def _all_skills(self) -> tuple[Skill, ...]:
        return (*self.profile.skills, *((self.profile.unlock,) if self.profile.unlock else ()))

    def _skills_locked(self) -> bool:
        return (self.tool.find_template_from_screen(self.templates["health_bar_icon"])
                and any(self.analyzer.is_skill_locked(slot) for slot in range(6)))

    def _unlock_skills(self) -> None:
        """Called again while any card is still locked, so a tap that did nothing is simply repeated."""
        skill = self.profile.unlock
        assert skill is not None and skill.slot is not None
        self.tool.click_unscaled(*self.analyzer.grid_to_coords((skill.slot, -1)))
        if skill.choose:
            self.sleep(1.5)
            self._choose_in_menu(skill.choose)
        self.sleep(skill.wait)

    def _skill_done(self) -> None:
        self.next_skill = (self.next_skill + 1) % len(self.profile.skills)
        self.stuck_screens = 0

    def _no_skill_ready(self) -> None:
        self.stuck_screens += 1
        if self.stuck_screens >= STUCK_SCREENS:
            self.stuck_screens = 0
            self._hand_over("No skill ready")

    def _hand_over(self, reason: str) -> None:
        """Something only the user can solve: show the emulator and wait."""
        self.needs_user = reason
        self.logger.warning(f"{reason}, over to you. Press F8 to continue")
        show_emulator()
        self.tool.pause()

    def _start_battle(self) -> None:
        # Some battles end without a "play again" screen, so also count one when the next is about to start
        if self.battle_started and self.seen_battle:
            self._count_play()
        if self._reached_max_plays():
            return
        self.logger.info(f"Start battle {self.plays + 1}/{self.profile.max_plays}")
        self.tool.click_found()
        self._new_battle(started=True)

    def _leave_battle(self) -> None:
        if self.battle_started:
            self._count_play()
        if not self._reached_max_plays():
            self.tool.click_found()

    def _raid_lost(self) -> bool:
        """GAME OVER in a raid; its only button leaves the battle, and is then the last thing that was found."""
        return (self._team_died() and self.tool.find_template_from_screen(self.templates["raid_over"])
                and self.tool.find_template_from_screen(self.templates["login_confirm"]))

    def _leave_lost_raid(self) -> None:
        if not self.lost:
            self.lost = True
            self.defeats += 1
            if self.defeats >= RAID_DEFEATS:
                self.defeats = 0
                self._hand_over(f"Lost {RAID_DEFEATS} raids in a row")
                return
        self.tool.click_found()

    def _count_play(self) -> None:
        # A lost raid counts too, on purpose: it costs as much spirit, and the plays are chosen to use up all of it
        self.plays += 1
        if not self.lost:
            self.defeats = 0
        self.battle_started = False

    def _reached_max_plays(self) -> bool:
        if self.plays < self.profile.max_plays:
            return False
        self.runner.stop("reached max plays")
        return True

    # ---- Between battles ----
    def _challenge_raid(self) -> None:
        """Enter a raid again that was not finished, or come back later while its button is grey."""
        x, y = self.tool.get_found_pos_unscaled()
        blue, _, red = self.tool.original_screen[y - 25:y + 25, x - 100:x + 100].reshape(-1, 3).mean(axis=0)
        if blue - red > 40:
            self.raid_wait_started = None
            self.tool.click_unscaled(x, y)
            return
        self.tool.click_unscaled(RAID_WINDOW_BACK_X, y)
        self.raid_outdated = True
        now, seconds = self.clock(), RAID_REFRESH_SECONDS
        if self.raid_wait_started is None:
            self.raid_wait_started, seconds = now, RAID_RETRY_SECONDS
        elif now - self.raid_wait_started >= RAID_WAIT_LIMIT:
            self.raid_wait_started = None
            self._hand_over(f"The raid is still closed after {RAID_WAIT_LIMIT} seconds")
            return
        self.logger.info(f"The raid cannot be entered yet, trying again in {seconds} seconds")
        self.raid_retry_at = now + seconds

    def _open_raids(self) -> None:
        self.tool.click_found()
        self.raid_outdated = False

    def _rewards_received(self) -> bool:
        """The list of new rewards is shown; its confirm button appears once all are revealed."""
        return (self.tool.find_template_from_screen(self.templates["raid_rewards_received"])
                and self.tool.find_template_from_screen(self.templates["raid_rewards_confirm"]))

    def _coleader_listed(self) -> bool:
        return self.analyzer.test_choose_coleader(self.profile.coleader)[0]

    def _choose_coleader(self) -> None:
        _, position = self.analyzer.test_choose_coleader(self.profile.coleader)
        self.tool.click_unscaled(*position)

    def _open_coleader_list(self) -> None:
        self._new_coleader_search()
        self.tool.click_found()

    def _search_coleader(self) -> None:
        """The co-leader is not on the visible part of the list: filter it, then scroll down, then open it again."""
        if self.profile.coleader_filter and not self.coleaders_filtered:
            self.tool.click_found()
        elif self.coleader_pages < COLEADER_PAGES:
            self.coleader_pages += 1
            self.tool.swipe(*COLEADER_PAGE, duration=0.8)      # slow, or the list keeps rolling
        else:
            self.coleader_searches += 1
            if self.coleader_searches >= COLEADER_SEARCHES:
                self.logger.error(f"No co-leader {self.profile.coleader} on the list")
                self.runner.stop("co-leader not found")
                return
            self.tool.click_unscaled(*COLEADER_LIST_BACK)

    def _set_coleader_filter(self) -> None:
        self.tool.click_found()     # tapping a filter that is still on would switch it off
        self.sleep(1)
        for name in self.profile.coleader_filter:
            if self.tool.find_template_from_screen(self.templates[f"filter_{name}"]):
                self.tool.click_found()
                self.sleep(0.5)
            else:
                self.logger.warning(f"No filter {name!r} on the screen")
        if self.tool.find_template_from_screen(self.templates["filter_close"]):
            self.tool.click_found()
            self.coleaders_filtered = True

    def _missing_from_team(self) -> list[str]:
        """What the team on the screen before a battle lacks. A co-leader that is not chosen yet is fine."""
        profile, has_card = self.profile, self.analyzer.is_card_in_prepared_team
        missing = []
        if profile.leader and not has_card(0, profile.leader):
            missing.append(f"leader {profile.leader}")
        copies: dict[str, int] = {}
        for skill in self._all_skills():
            if not skill.card:
                continue
            if skill.slot is None:
                copies[skill.card] = max(copies.get(skill.card, 0), skill.copy)
            elif skill.slot != 5 and not has_card(skill.slot, skill.card):
                missing.append(f"{skill.card} at position {skill.slot}")
        for card, needed in copies.items():
            needed -= card == profile.coleader
            found = sum(has_card(slot, card) for slot in range(5))
            if found < needed:
                missing.append(f"{card} ({found} of {needed})")
        if not self.tool.find_template_from_screen(self._find(*EMPTY_COLEADER_SLOTS)) and not has_card(5, profile.coleader):
            missing.append(f"co-leader {profile.coleader}")
        return list(dict.fromkeys(missing))

    def _wrong_team(self) -> bool:
        if not self.tool.find_template_from_screen(self._find(*EMPTY_COLEADER_SLOTS, *START_BUTTONS)):
            return False
        if self._missing_from_team():
            return True
        self.wrong_team_screens = 0
        return False

    def _stop_wrong_team(self) -> None:
        self.wrong_team_screens += 1
        if self.wrong_team_screens >= WRONG_TEAM_SCREENS:
            self.missing = self._missing_from_team()
            self.logger.error(f"Wrong team, missing: {', '.join(self.missing)}")
            self.runner.stop("wrong team")

    def _use_potion(self) -> None:
        if self.potions_used >= self.profile.max_potions:
            self.runner.stop("reached max potions")
            return
        _, y = self.tool.get_found_pos_unscaled()
        self.tool.click_unscaled(MENU_CENTRE_X, y)
        self.sleep(2)
        if confirm := self._find_confirm_button():
            self.tool.click_unscaled(*confirm)
            self.potions_used += 1
            self.logger.info(f"Used potion {self.potions_used}/{self.profile.max_potions}")


def redness(image: MatLike) -> MatLike:
    """How much redder than blue and green each pixel is; grey, white and every other colour become black."""
    blue, green, red = cv2.split(image)
    return cv2.subtract(red, cv2.max(blue, green))


def show_emulator() -> None:
    from autoplay.core.window import TopMostWindow     # Windows only
    window = TopMostWindow("雷電模擬器")
    if window.hwnd:
        window.bring_to_front()
