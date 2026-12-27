"""Play levels: deploy cats as soon as they are affordable, upgrade the income, click through the menus."""
import time
from collections.abc import Callable, Sequence

from cv2.typing import MatLike

from autoplay.core.logger import Logger
from autoplay.core.runner import GameRunner, Rule
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import load_templates
from autoplay.games.battle_cats import ASSET_DIR, prepare
from autoplay.games.battle_cats.cat_food import cat_food_rule
from autoplay.games.battle_cats.reader import SLOTS, crop, read_money, read_slots
from autoplay.games.battle_cats.units import Unit, load_catalog

# Slots 0-4 are the upper row, 5-9 the lower row
DEFAULT_PRIORITY = (1, 3, 8, 5, 6, 7, 9, 2, 0, 4)


def identify_team(screen: MatLike) -> list[Unit | None]:
    catalog = load_catalog()
    return [catalog.identify(crop(screen, box)) for box in SLOTS]


def choose_cats(screen: MatLike, priority: Sequence[int]) -> list[int]:
    """The slots to deploy now, most important first, without spending more than there is."""
    money = read_money(screen)
    if money is None:
        return []
    left = money[0]
    slots = read_slots(screen)
    chosen = []
    for index in priority:
        price = slots[index].price
        if price is not None and price <= left:
            chosen.append(index)
            left -= price
    return chosen


class Battle:
    def __init__(
        self,
        tool: ScriptTool,
        priority: Sequence[int] = DEFAULT_PRIORITY,
        use_catamin: bool = True,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        prepare(tool)
        self.tool = tool
        self.priority = priority
        self.logger = Logger("battle cats")
        self.deploying = True
        self.use_catamin = use_catamin
        self.team_shown = False
        self._chosen: list[int] = []

        templates = load_templates(ASSET_DIR, tool.scale_factor)
        self._pause_button = templates["pause_button"]
        # "要使用1個喵力達A嗎？", asked when a level cannot be played again yet. The yes button comes
        # last, so that is what gets clicked
        self._catamin_dialog = [templates[name] for name in
                                ("unable_continue_recover", "catamin_a_question", "yes_button")]

        def find(*names: str) -> list:
            return [templates[name] for name in names]

        self.runner = GameRunner(tool, [
            cat_food_rule(tool, templates),
            Rule("level finished", find("first_finish"), tool.pause, wait=0),
            Rule("use Catamin A", self._can_use_catamin, tool.click_found, when=lambda: self.use_catamin),
            Rule("cannot continue", find("unable_continue", "unable_continue_recover"), tool.pause, wait=0),
            Rule("confirm", find("yes_button", "yes_recover_stamina")),
            Rule("next level", find("back_to_map", "start_battle")),
            Rule("conversation", find("conversation_box", "conversation_box_2"), tool.click_center),
            Rule("upgrade income", find("money_lv1", "money_lv1_2"), when=self._in_battle),
            Rule("deploy", self._can_deploy, self._deploy, wait=0, when=self._in_battle),
        ], idle_wait=0.1, sleep=sleep)

    def run(self) -> None:
        self.tool.register_hotkey("f7", lambda event: self.toggle_deploying())
        self.tool.register_hotkey("f10", lambda event: self.toggle_catamin())
        self.runner.run()

    def toggle_deploying(self) -> None:
        self.deploying = not self.deploying
        self.logger.info(f"Deploying cats: {'on' if self.deploying else 'off'}")

    def toggle_catamin(self) -> None:
        self.use_catamin = not self.use_catamin
        self.logger.info(f"Using Catamin A: {'on' if self.use_catamin else 'off'}")

    def _can_use_catamin(self) -> bool:
        return all(self.tool.find_template_from_screen(template) for template in self._catamin_dialog)

    def _in_battle(self) -> bool:
        in_battle = self.tool.find_template_from_screen(self._pause_button)
        if not in_battle:
            self.team_shown = False
        elif not self.team_shown:
            self._show_team()
        return in_battle

    def _show_team(self) -> None:
        team = identify_team(self.tool.original_screen)
        if any(team):       # nothing is recognised while the battle fades in
            self.logger.info("Team: " + ", ".join(str(unit) if unit else "-" for unit in team))
            self.team_shown = True

    def _can_deploy(self) -> bool:
        self._chosen = choose_cats(self.tool.original_screen, self.priority) if self.deploying else []
        return bool(self._chosen)

    def _deploy(self) -> None:
        self.tool.click_in_order_unscaled([
            (SLOTS[index].x1 + SLOTS[index].width // 2, SLOTS[index].y1 + SLOTS[index].height // 2)
            for index in self._chosen
        ])
