"""Play the same stage again and again: open it on the map, fight, leave the results, repeat.

Only taps and swipes, so it works with or without a mod. In a battle the plane shoots by itself;
it is dragged to the bottom centre of the screen and stays there.
"""
import time
from collections.abc import Callable

import cv2
import numpy as np

from autoplay.config import config
from autoplay.core.logger import Logger
from autoplay.core.runner import GameRunner, Rule
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import TemplateManifest, load_templates
from autoplay.games.thunder_fighter import ASSET_DIR

# The plane follows how far the finger moves, and stops at the edge of the screen
PLANE_START = (450, 1070)
PLANE_BOTTOM = (450, 1580)
# Inside the two bars of the pause button: x, y, width, height. The rest of the button lets the battle shine
# through, so a template of it fails when something bright is behind it; the bars always have this color
PAUSE_BARS = ((46, 36, 5, 23), (70, 36, 5, 23))
PAUSE_COLOR = (255, 192, 1)     # BGR
PAUSE_TOLERANCE = 40
LOW_POWER_CONFIRM = (625, 843)
PLANE_DRAGS = 3             # per battle: the first may come before the plane can be moved

START_TRIES = 5             # how often to press the start button before giving up, for example without stamina
STUCK_SECONDS = 40          # how long nothing known may be on the screen
BATTLE_SECONDS = 300        # how long a battle may take


def available_stages() -> list[int]:
    """The stages that have images."""
    return sorted(int(name.split("_")[1]) for name in TemplateManifest(ASSET_DIR).entries
                  if name.startswith("stage_") and name.endswith("_title"))


class Farm:
    def __init__(
        self,
        tool: ScriptTool,
        stage: int,
        max_plays: int,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if stage not in available_stages():
            raise ValueError(f"No images for stage {stage}, only for: {', '.join(map(str, available_stages()))}")
        self.tool = tool
        self.tool.ignore_dimmed = True      # the map stays visible behind the window of a stage
        self.stage = stage
        self.max_plays = max_plays          # 0: until the stamina is used up
        self.clock = clock
        self.logger = Logger("thunder")
        self.templates = load_templates(ASSET_DIR, tool.scale_factor)
        self.plays = 0
        self.failed = False
        self.start_tries = 0
        self.drags = 0
        self.battle_started_at: float | None = None
        self.last_known_at = clock()
        self.sleep = sleep
        self.runner = GameRunner(tool, self._build_rules(), idle_action=self._check_stuck, idle_wait=0.5,
                                 on_step=self._on_step, sleep=self._sleep)

    def run(self) -> None:
        self.logger.info(f"Start stage {self.stage}: {self.max_plays or 'unlimited'} plays")
        self.last_known_at = self.clock()
        self.runner.run()
        self.logger.info(f"Finished {self.plays} / {self.max_plays or 'unlimited'} plays")

    def _build_rules(self) -> list[Rule]:
        return [
            Rule("leave results", self.templates["continue"], self._leave_results, wait=1.5),
            Rule("battle", self._in_battle, self._battle, wait=1),
            Rule("accept low power", self.templates["low_power"],
                 lambda: self.tool.click_unscaled(*LOW_POWER_CONFIRM), wait=4),
            Rule("start battle", self._stage_opened, self._start_battle, wait=4),
            Rule("open stage", self.templates[f"stage_{self.stage}_node"], wait=1),
        ]

    def _sleep(self, seconds: float) -> None:
        """Time that the user paused counts neither as a long battle nor as being stuck."""
        if not self.tool.paused:
            self.sleep(seconds)
            return
        start = self.clock()
        self.sleep(seconds)
        paused = self.clock() - start
        self.last_known_at += paused
        if self.battle_started_at is not None:
            self.battle_started_at += paused

    def _on_step(self, rule: Rule | None) -> None:
        if rule:
            self.last_known_at = self.clock()

    def _in_battle(self) -> bool:
        """The pause button is there, and no window darkens it."""
        for x, y, width, height in PAUSE_BARS:
            bar = self.tool.original_screen[y:y + height, x:x + width].astype(int)
            if (np.abs(bar - PAUSE_COLOR).max(axis=2) < PAUSE_TOLERANCE).mean() < 0.8:
                return False
        return True

    def _stage_opened(self) -> bool:
        """The window of the right stage is open; its start button is then the last thing that was found."""
        return (self.tool.find_template_from_screen(self.templates[f"stage_{self.stage}_title"])
                and self.tool.find_template_from_screen(self.templates["start"]))

    def _start_battle(self) -> None:
        if self.start_tries >= START_TRIES:
            self._give_up("The battle does not start")
            return
        self.start_tries += 1
        self.tool.click_found()

    def _battle(self) -> None:
        if self.battle_started_at is None:
            self.battle_started_at = self.clock()
            self.start_tries = 0
            self.drags = 0
        if self.drags < PLANE_DRAGS:
            self.drags += 1
            self.tool.swipe(*PLANE_START, *PLANE_BOTTOM, duration=0.4)
        elif self.clock() - self.battle_started_at > BATTLE_SECONDS:
            self._give_up("The battle does not end")

    def _leave_results(self) -> None:
        # The button may still be there on the next screenshot, so count a battle only once
        if self.battle_started_at is not None:
            self.plays += 1
            self.logger.info(f"Play {self.plays} / {self.max_plays or 'unlimited'} done, "
                             f"{self.clock() - self.battle_started_at:.0f} seconds")
            self.battle_started_at = None
        self.tool.click_found()
        if self.max_plays and self.plays >= self.max_plays:
            self.runner.stop("all plays done")

    def _check_stuck(self) -> None:
        if self.clock() - self.last_known_at > STUCK_SECONDS:
            # Without stamina the game offers to use or buy some, which only the user may do
            self._give_up("The battle did not start, probably out of stamina" if self.start_tries else "Unknown screen")

    def _give_up(self, reason: str) -> None:
        """Never tap on an unknown screen: a button there may spend diamonds."""
        self.failed = True
        path = config.screenshot_dir / "thunder_stuck.png"
        cv2.imwrite(str(path), self.tool.original_screen)
        self.runner.stop(f"{reason}, see {path}")
