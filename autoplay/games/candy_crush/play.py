"""Play level after level: use the party booster, tap through the windows in between, and swap candies when stuck."""
import time
from collections.abc import Callable

import cv2

from autoplay.config import config
from autoplay.core.logger import Logger
from autoplay.core.runner import GameRunner, Rule
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import Template, load_templates
from autoplay.games.candy_crush import ASSET_DIR
from autoplay.games.candy_crush.board import find_move

BUTTONS = ("letsgo_btn", "next_btn", "ok_btn", "start_btn", "continue_btn", "play_btn",
           "claim_btn", "sweet_btn", "close_btn", "skip", "egg", "rare")
# A cross may close a window whose button is still appearing, so wait this many screenshots first
SCREENS_BEFORE_CROSS = 5

SECONDS_BEFORE_MOVES = 30       # without any button between levels: the level needs moves
SECONDS_BETWEEN_ROUNDS = 20
MOVES_PER_ROUND = 6
FAILED_LOOKS = 3                # screenshots without a move before the round ends
EMPTY_ROUNDS = 2                # rounds without a single move before asking for help
PAUSED_SECONDS = 10             # a longer gap between screenshots means the script was paused


class CandyCrush:
    def __init__(
        self,
        tool: ScriptTool,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.tool = tool
        self.sleep = sleep
        self.clock = clock
        self.logger = Logger("candy")
        self.screens_without_button = 0
        self.last_screen = clock()
        self.moves_at = clock() + SECONDS_BEFORE_MOVES      # when to start swapping candies
        self.moves_left = 0
        self.failed_looks = 0
        self.moved = False          # in this round
        self.empty_rounds = 0

        templates = load_templates(ASSET_DIR, tool.scale_factor)

        def group(*names: str) -> list[Template]:
            found: list[Template] = []
            for name in names:
                entry = templates[name]
                found += entry if isinstance(entry, list) else [entry]
            return found

        self.runner = GameRunner(tool, [
            # The booster is on the screen during the whole level, so using it says nothing about progress
            Rule("launch booster", group("launch_btn"), self._use_booster, wait=0.5),
            Rule("swap candies", lambda: True, self._swap_candies, when=lambda: self.moves_left > 0),
            Rule("choose booster", group("bomb"), self._use_booster, wait=0.2),
            Rule("tap button", group(*BUTTONS), self._tap_button, wait=0.2),
            Rule("close window", group("cross"), self._tap_button, wait=0.2,
                 when=lambda: self.screens_without_button >= SCREENS_BEFORE_CROSS),
        ], on_screen=self._start_round_when_stuck, idle_action=self._no_button, idle_wait=0.2, sleep=sleep)

    def run(self) -> None:
        self.runner.run()

    def _start_round_when_stuck(self) -> None:
        now = self.clock()
        if now - self.last_screen > PAUSED_SECONDS:
            self.moves_at += now - self.last_screen
        self.last_screen = now
        if not self.moves_left and now >= self.moves_at:
            self.logger.info("No button for a while, swapping candies")
            self.moves_left = MOVES_PER_ROUND
            self.failed_looks = 0
            self.moved = False

    def _use_booster(self) -> None:
        self.tool.click_found()
        self.screens_without_button = 0

    def _tap_button(self) -> None:
        self._use_booster()
        self.empty_rounds = 0
        self.moves_at = self.clock() + SECONDS_BEFORE_MOVES

    def _no_button(self) -> None:
        self.screens_without_button += 1

    def _swap_candies(self) -> None:
        move = find_move(self.tool.original_screen)
        if move:
            (x1, y1), (x2, y2) = move
            self.tool.swipe(x1, y1, x2, y2, duration=0.2)
            self.moves_left -= 1
            self.moved = True
            self.sleep(2.5)     # candies keep falling
        else:
            self.failed_looks += 1
            if self.failed_looks >= FAILED_LOOKS:
                self.moves_left = 0
        if self.moves_left == 0:
            self._end_round()

    def _end_round(self) -> None:
        self.moves_at = self.clock() + SECONDS_BETWEEN_ROUNDS
        self.empty_rounds = 0 if self.moved else self.empty_rounds + 1
        if self.empty_rounds < EMPTY_ROUNDS:
            return
        self.empty_rounds = 0
        path = config.screenshot_dir / f"candy_unknown_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png"
        cv2.imwrite(str(path), self.tool.original_screen)
        self.logger.warning(f"No button and no move, over to you. Press F8 to continue. Saved {path}")
        self.tool.pause()
