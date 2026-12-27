"""Keep the Gamatoto expedition (加碼多多探險隊) going."""
import time
from collections.abc import Callable

from autoplay.core.runner import GameRunner, Rule
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import load_templates
from autoplay.games.battle_cats import ASSET_DIR, prepare
from autoplay.games.battle_cats.cat_food import cat_food_rule


def create_expedition(tool: ScriptTool, sleep: Callable[[float], None] = time.sleep) -> GameRunner:
    prepare(tool)
    templates = load_templates(ASSET_DIR, tool.scale_factor)

    def find(*names: str) -> list:
        return [templates[name] for name in names]

    return GameRunner(tool, [
        cat_food_rule(tool, templates),
        Rule("start exploring", find("yes_start_explore", "yes_start_explore2")),
        Rule("confirm energy", find("accept_use_energy")),
        Rule("replace worker", find("yes_replace_worker")),
        Rule("use energy", find("energyC", "energyB", "energyA")),
        Rule("bonus reward", find("accept_bonus_reward")),
        Rule("explore result", find("explore_result")),
        Rule("close area choice", find("close_area_choice")),     # opened by tapping the middle
        Rule("explore again", find("re_explore", "re_explore2")),
        Rule("close popup", find("popup_box_edge")),
    ], idle_action=lambda: tool.click_unscaled(800, 570), idle_wait=2, sleep=sleep)
