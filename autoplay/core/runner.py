"""The loop shared by every game: take a screenshot, act on the first rule that matches, repeat.

    rules = [
        Rule("empty coleader", templates["is_empty_coleader"], wait=0.5),
        Rule("start battle", templates["confirm_to_battle"], action=count_battle, wait=5),
    ]
    GameRunner(tool, rules).run()
"""
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from autoplay.core.logger import Logger
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import Template


@dataclass
class Rule:
    """What to do when something is on the screen. Rules are tried in order; the first match wins."""
    name: str
    # Template(s) to look for, or a function that inspects the screen itself
    detect: Template | list[Template] | Callable[[], bool]
    # Called on a match. Defaults to clicking the template that was found
    action: Callable[[], None] | None = None
    # Seconds to wait afterwards, for the game to react
    wait: float = 0.5
    # The rule is skipped while this returns False
    when: Callable[[], bool] | None = None


class GameRunner:
    """Runs rules until the exit key is pressed or an action calls stop()."""

    def __init__(
        self,
        tool: ScriptTool,
        rules: Sequence[Rule],
        *,
        on_screen: Callable[[], None] | None = None,
        idle_action: Callable[[], None] | None = None,
        idle_wait: float = 1.0,
        on_step: Callable[[Rule | None], None] | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """
        on_screen: called after every screenshot, before the rules.
        idle_action, idle_wait: what to do, and how long to wait, when no rule matches.
        on_step: called with the rule that matched, before its action, or with None; for showing what goes on.
        """
        for rule in rules:
            if callable(rule.detect) and rule.action is None:
                raise ValueError(f"Rule {rule.name!r} detects with a function, so it needs an action")
        self.tool = tool
        self.rules = list(rules)
        self.on_screen = on_screen
        self.idle_action = idle_action
        self.idle_wait = idle_wait
        self.on_step = on_step
        self.sleep = sleep
        self.logger = Logger("runner")
        self._stopped = False
        self.stop_reason = ""

    def stop(self, reason: str) -> None:
        self.logger.info(f"Stop: {reason}")
        self.stop_reason = reason
        self._stopped = True

    def run(self) -> None:
        self._stopped = False
        while not self._stopped and not self.tool.quit:
            if self.tool.paused:
                self.sleep(0.1)
                continue
            self.step()

    def step(self) -> Rule | None:
        """Handle one screenshot and return the rule that matched, if any."""
        self.tool.screencap()
        if self.on_screen:
            self.on_screen()

        for rule in self.rules:
            if (rule.when is None or rule.when()) and self._matches(rule):
                self.logger.info(rule.name)
                if self.on_step:
                    self.on_step(rule)
                (rule.action or self.tool.click_found)()
                if not self._stopped:
                    self.sleep(rule.wait)
                return rule

        if self.on_step:
            self.on_step(None)
        if self.idle_action:
            self.idle_action()
        if not self._stopped:
            self.sleep(self.idle_wait)
        return None

    def _matches(self, rule: Rule) -> bool:
        if callable(rule.detect):
            return rule.detect()
        return self.tool.find_template_from_screen(rule.detect)
