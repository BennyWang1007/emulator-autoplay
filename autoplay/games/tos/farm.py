"""Play the same level again and again: pick a co-leader, fight, recover stamina, repeat."""
import time
from collections.abc import Callable

from autoplay.core.logger import Logger
from autoplay.core.runner import GameRunner, Rule
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import load_templates
from autoplay.games.tos import ASSET_DIR
from autoplay.games.tos.analyzer import CardScreenAnalyzer
from autoplay.games.tos.profile import Profile, Skill

# The button moves with the level and game version, so accept every known position
START_BUTTONS = ("confirm_to_battle", "confirm_to_battle_high", "confirm_to_battle_wide", "confirm_to_battle_low")
EMPTY_COLEADER_SLOTS = ("is_empty_coleader1", "is_empty_coleader2", "is_empty_coleader3", "is_empty_coleader_new")
POPUPS = ("stamina_recovered", "level_up", "first_level_clear", "skill_lv_up")

# These templates are the icon at the left of a row; the click goes to the text beside it
ICON_POTIONS = {"stamina_potion_max", "stamina_potion_100", "stamina_potion_50"}
ICON_TO_ROW_OFFSET = 180


class Farm:
    def __init__(
        self,
        tool: ScriptTool,
        profile: Profile,
        analyzer: CardScreenAnalyzer | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.tool = tool
        self.profile = profile
        self.logger = Logger("tos")
        self.templates = load_templates(ASSET_DIR, tool.scale_factor)
        if analyzer is None:
            analyzer = CardScreenAnalyzer(tool.get_screen_size(), dont_load_templates=True)
            analyzer.load_cards({profile.coleader, *(skill.card for skill in profile.skills)})
        self.analyzer = analyzer

        self.plays = 0
        self.potions_used = 0
        self.battle_started = False     # a battle was started and not counted yet
        self.seen_battle = False        # ... and its battle screen was seen
        self.skills_used = 0
        self.potion_selected = False
        self._ready_skill: Skill | None = None
        self._coleader_pos = (0, 0)

        self.runner = GameRunner(
            tool, self._build_rules(), on_screen=lambda: analyzer.set_screen(tool.original_screen), sleep=sleep
        )

    def run(self) -> None:
        self.logger.info(f"Start {self.profile.name}: {self.profile.max_plays} plays, "
                         f"at most {self.profile.max_potions} potions")
        self.runner.run()
        self.logger.info(f"Finished {self.plays} plays, used {self.potions_used} potions")

    def _build_rules(self) -> list[Rule]:
        """In order of priority: only the first rule that matches a screenshot is used."""
        profile = self.profile
        rules = []
        if profile.rune_move:
            rules.append(Rule("move runes", self._find("health_bar_icon"), action=self._move_runes))
        rules += [
            Rule(f"skill of {skill.card}", self._skill_detector(index, skill), action=self._use_skill, wait=skill.wait)
            for index, skill in enumerate(profile.skills)
        ]
        if profile.level_names:
            rules.append(Rule("enter level", self._find(*profile.level_names)))
        rules += [
            Rule("empty co-leader", self._find(*EMPTY_COLEADER_SLOTS)),
            self._choose_coleader_rule(),
            Rule("confirm co-leader", self._find("confirm_coleader"), wait=1.5),
            Rule("start battle", self._find(*START_BUTTONS), action=self._start_battle, wait=profile.battle_start_wait),
            # This button looks like others, so only look for it after choosing a potion
            Rule("confirm potion", self._find("confirm_use_potion"), action=self._confirm_potion,
                 when=lambda: self.potion_selected),
            Rule("choose potion", self._find(*profile.potions), action=self._choose_potion, wait=2),
            Rule("close popup", self._find(*POPUPS)),
            Rule("play again", self._find("play_again"), action=self._leave_battle, wait=1),
        ]
        if profile.level_names:
            rules.append(Rule("back to menu", self._find("back_to_menu"), action=self._leave_battle))
        return rules

    def _find(self, *names: str) -> list:
        return [self.templates[name] for name in names]

    # ---- Battle ----
    def _move_runes(self) -> None:
        self.seen_battle = True
        route = [self.analyzer.grid_to_coords(position) for position in self.profile.rune_move]
        self.tool.move_route(route, max_offset=5)

    def _skill_detector(self, index: int, skill: Skill) -> Callable[[], bool]:
        card_id = self.analyzer.name_to_id(skill.card)

        def is_ready() -> bool:
            if not self.profile.repeat_skills and index != self.skills_used:
                return False
            self._ready_skill = skill
            return self.analyzer.test_position_and_avail(skill.slot, card_id) == (True, True)
        return is_ready

    def _use_skill(self) -> None:
        assert self._ready_skill
        self.tool.click_unscaled(*self.analyzer.grid_to_coords((self._ready_skill.slot, -1)))
        self.skills_used += 1

    def _start_battle(self) -> None:
        # Some battles end without a "play again" screen, so also count one when the next is about to start
        if self.battle_started and self.seen_battle:
            self._count_play()
        if self._reached_max_plays():
            return
        self.logger.info(f"Start battle {self.plays + 1}/{self.profile.max_plays}")
        self.tool.click_found()
        self.battle_started = True
        self.seen_battle = False
        self.skills_used = 0

    def _leave_battle(self) -> None:
        if self.battle_started:
            self._count_play()
        if not self._reached_max_plays():
            self.tool.click_found()

    def _count_play(self) -> None:
        self.plays += 1
        self.battle_started = False

    def _reached_max_plays(self) -> bool:
        if self.plays < self.profile.max_plays:
            return False
        self.runner.stop("reached max plays")
        return True

    # ---- Co-leader ----
    def _choose_coleader_rule(self) -> Rule:
        name = f"coleader_{self.profile.coleader}"
        if name in self.templates:
            return Rule("choose co-leader", self._find(name))
        return Rule("choose co-leader", self._find_coleader,
                    action=lambda: self.tool.click_unscaled(*self._coleader_pos))

    def _find_coleader(self) -> bool:
        found, self._coleader_pos = self.analyzer.test_choose_coleader(self.profile.coleader)
        return found

    # ---- Stamina ----
    def _choose_potion(self) -> None:
        if self.potions_used >= self.profile.max_potions:
            self.runner.stop("reached max potions")
            return
        x, y = self.tool.get_found_pos_unscaled()
        if self.profile.potions[self.tool.last_found_index] in ICON_POTIONS:
            x += ICON_TO_ROW_OFFSET
        self.tool.click_unscaled(x, y)
        self.potions_used += 1
        self.potion_selected = True
        self.logger.info(f"Use potion {self.potions_used}/{self.profile.max_potions}")

    def _confirm_potion(self) -> None:
        self.tool.click_found()
        self.potion_selected = False
