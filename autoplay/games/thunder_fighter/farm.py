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
from autoplay.core.templates import Template, load_templates
from autoplay.games.thunder_fighter import ASSET_DIR
from autoplay.games.thunder_fighter.stage_map import TITLE_TOPS, Titles, find_scroll, find_stars, load_positions

# The plane follows how far the finger moves, and stops at the edge of the screen
PLANE_START = (450, 1070)
PLANE_BOTTOM = (450, 1580)
# Inside the two bars of the pause button: x, y, width, height. The rest of the button lets the battle shine
# through, so a template of it fails when something bright is behind it; the bars always have this color
PAUSE_BARS = ((46, 36, 5, 23), (70, 36, 5, 23))
PAUSE_COLOR = (255, 192, 1)     # BGR
PAUSE_TOLERANCE = 40
LOW_POWER_CONFIRM = (625, 843)
# The window to refill stamina. The ad button is blue and the one for diamonds yellow;
# each is gray once it is used up for today
AD_BUTTON = (648, 966)
DIAMOND_BUTTON = (253, 966)
REFILL_CLOSE = (818, 376)
BUTTON_EDGE = 105           # from the center of a button to where nothing is written on it
PRICE_SCORE = 0.95          # the price must be the known one, as the game does not ask again

# The map. Where the stars of a stage must be before it is tapped: clear of the buttons around the map
STAGE_TOP, STAGE_BOTTOM = 560, 1390
STAGE_BOTTOM_LEFT = 1300    # ... above the button for quick sweeps, for stages with x below LEFT_SIDE
LEFT_SIDE = 250
STARS_BELOW = 58            # from the middle of a stage to its stars
SWIPE_X, SWIPE_Y = 700, 850
SWIPE_GAIN = 2.5            # the map keeps sliding after a swipe, and goes about this much farther than the finger
SWIPE_LIMITS = (60, 330)
CLOSE_X, CLOSE_BELOW_TITLE = 798, 14
ZERO_SCORE = 0.95           # of the number of attempts that are left today

PLANE_DRAGS = 5             # per battle: the first ones may come before the plane can be moved

MAP_TRIES = 40              # screenshots of the map without getting closer to the stage before giving up
MAP_FAR = 1500              # so far away that the map need not stand still before the next swipe
MAP_PROGRESS = 100
PRESS_WAIT = 0.3            # after a button that opens something: look again soon, as it takes 1 to 10 seconds
START_AGAIN = 4             # seconds before the start button is pressed again, as its window may still be closing
CONFIRM_AGAIN = 2           # ... and the one that accepts low power
START_TRIES = 5             # how often to press the start button before giving up, for example without stamina
STUCK_SECONDS = 40          # how long nothing known may be on the screen
AD_SECONDS = 120            # ... after an ad was started
BATTLE_SECONDS = 300        # how long a battle may take


def available_stages() -> list[int]:
    """The stages whose place on the map and title are known."""
    return sorted(load_positions())


class Farm:
    def __init__(
        self,
        tool: ScriptTool,
        stage: int,
        max_plays: int,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        use_ads: bool = False,
        use_diamonds: bool = False,
    ) -> None:
        """use_ads, use_diamonds: how to refill the stamina when it is used up; ads come first, they are free."""
        if stage not in available_stages():
            raise ValueError(f"Stage {stage} is not known, only {min(available_stages())} to {max(available_stages())}")
        self.tool = tool
        self.tool.ignore_dimmed = True      # the map stays visible behind the window of a stage
        self.stage = stage
        self.max_plays = max_plays          # 0: until the stamina is used up
        self.clock = clock
        self.logger = Logger("thunder")
        self.templates = load_templates(ASSET_DIR, tool.scale_factor)
        self.positions = load_positions()
        self.titles = Titles()
        self.title_top = 0                  # in the window that is open
        self.last_scroll: int | None = None     # of the map, on the screenshot before
        self.map_tries = 0
        self.map_distance: float | None = None      # the shortest one to the stage since the last battle
        self.close_stage_tries = 0
        self.plays = 0
        self.failed = False
        self.use_ads = use_ads
        self.use_diamonds = use_diamonds
        self.refilled = False       # since the last battle
        self.watching_ad = False
        self.close_tries = 0
        self.start_tries = 0
        self.started_at: float | None = None        # when start was pressed or low power accepted
        self.confirmed_at: float | None = None      # when low power was accepted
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
            *(Rule("accept low power", self.templates[name], self._accept_low_power, wait=PRESS_WAIT)
              for name in ("low_power", "low_power_preset")),
            Rule("refill stamina", self.templates["refill"], self._refill, wait=3),
            Rule("no attempts left", self._no_attempts_left, lambda: self.runner.stop("no attempts left")),
            Rule("start battle", self._stage_opened, self._start_battle, wait=PRESS_WAIT),
            Rule("close other stage", self._other_stage_opened, self._close_stage, wait=1),
            Rule("open stage", self.templates["map"], self._open_stage, wait=0.7),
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

    def _no_attempts_left(self) -> bool:
        """The window of the right stage is open, and it cannot be played again today: only odd ones have no limit."""
        if not self._stage_opened():
            return False
        zero = "no_attempts_boss" if self.title_top == TITLE_TOPS["start_boss"] else "no_attempts"
        return (self.tool.find_template_from_screen(self.templates[zero])
                and self.tool.found_score > ZERO_SCORE)

    def _stage_opened(self) -> bool:
        """The window of the right stage is open; its start button is then the last thing that was found."""
        return self._read_window() == self.stage

    def _other_stage_opened(self) -> bool:
        return self._read_window() not in (None, self.stage)

    def _read_window(self) -> int | None:
        for button, top in TITLE_TOPS.items():
            if self.tool.find_template_from_screen(self.templates[button]):
                self.title_top = top
                return self.titles.read(self.tool.original_screen, top)
        return None

    def _close_stage(self) -> None:
        self.close_stage_tries += 1
        if self.close_stage_tries > START_TRIES:
            self._give_up("Another stage opens")
            return
        self.tool.click_unscaled(CLOSE_X, self.title_top + CLOSE_BELOW_TITLE)

    def _open_stage(self) -> None:
        """Scroll until the stage is on the screen, wait until the map stands still, and tap the stage."""
        self.map_tries += 1
        if self.map_tries > MAP_TRIES:
            self._give_up("The stage was not found")
            return
        image = self.templates["stars"]
        assert isinstance(image, Template)
        stars = find_stars(self.tool.screen_gray, image.template, self.tool.scale_factor)
        scroll, last = find_scroll(stars, self.positions), self.last_scroll
        self.last_scroll = scroll
        if scroll is None:
            self._swipe_map(-SWIPE_LIMITS[1])       # above the last stage, where all is locked: go down
            return
        x, height = self.positions[self.stage]
        y = scroll - height
        distance = (STAGE_TOP + STAGE_BOTTOM_LEFT) // 2 - y
        if self.map_distance is None or abs(distance) < self.map_distance - MAP_PROGRESS:
            self.map_distance = abs(distance)
            self.map_tries = 0
        if abs(distance) > MAP_FAR:
            self._swipe_map(distance / SWIPE_GAIN)
        elif last is not None and abs(scroll - last) <= 4:
            if STAGE_TOP <= y <= (STAGE_BOTTOM if x > LEFT_SIDE else STAGE_BOTTOM_LEFT):
                self.last_scroll = None
                self.tool.click_unscaled(x, y - STARS_BELOW)
            else:
                self._swipe_map(distance / SWIPE_GAIN)

    def _swipe_map(self, distance: float) -> None:
        """Move the map down by about this much, or up when it is negative."""
        low, high = SWIPE_LIMITS
        length = int(min(max(abs(distance), low), high))
        half = length // 2 if distance > 0 else -(length // 2)
        self.last_scroll = None
        self.tool.swipe(SWIPE_X, SWIPE_Y - half, SWIPE_X, SWIPE_Y + half, duration=0.7)

    def _start_battle(self) -> None:
        now = self.clock()
        if self.started_at is not None and now - self.started_at < START_AGAIN:
            return
        if self.start_tries >= START_TRIES:
            self._give_up("The battle does not start")
            return
        self.start_tries += 1
        self.started_at = now
        self.tool.click_found()

    def _accept_low_power(self) -> None:
        now = self.clock()
        if self.confirmed_at is not None and now - self.confirmed_at < CONFIRM_AGAIN:
            return
        self.started_at = self.confirmed_at = now
        self.tool.click_unscaled(*LOW_POWER_CONFIRM)

    def _refill(self) -> None:
        """Refill once when the start button asked for it, close the window, and try to start again."""
        self.watching_ad = False
        self.started_at = None      # the start button was answered, so it may be pressed again
        if self.start_tries and self.refilled:
            self._give_up("The refill did not work")
        elif self.start_tries:
            if self.use_ads and self._is_colored(AD_BUTTON):
                self.logger.info("Refill: ad")
                self.watching_ad = True
                self._press_refill(AD_BUTTON)
            elif self.use_diamonds and self._is_colored(DIAMOND_BUTTON) and self._price_is_known():
                self.logger.info("Refill: 50 diamonds")
                self._press_refill(DIAMOND_BUTTON)
            else:
                self.runner.stop("out of stamina")
        elif self.close_tries >= START_TRIES:
            self._give_up("The refill window does not close")
        else:
            self.close_tries += 1
            self.tool.click_unscaled(*REFILL_CLOSE)

    def _press_refill(self, button: tuple[int, int]) -> None:
        self.refilled = True
        self.start_tries = self.close_tries = 0
        self.tool.click_unscaled(*button)

    def _is_colored(self, button: tuple[int, int]) -> bool:
        x, y = button[0] - BUTTON_EDGE, button[1]
        blue, _, red = self.tool.original_screen[y - 15:y + 15, x - 10:x + 10].reshape(-1, 3).mean(axis=0)
        return bool(abs(red - blue) > 80)

    def _price_is_known(self) -> bool:
        return self.tool.find_template_from_screen(self.templates["diamond_price"]) and self.tool.found_score > PRICE_SCORE

    def _battle(self) -> None:
        if self.battle_started_at is None:
            self.battle_started_at = self.clock()
            self.start_tries = self.close_tries = 0
            self.refilled = self.watching_ad = False
            self.drags = self.map_tries = self.close_stage_tries = 0
            self.last_scroll = self.map_distance = None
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
        if self.clock() - self.last_known_at > (AD_SECONDS if self.watching_ad else STUCK_SECONDS):
            self._give_up("Unknown screen")

    def _give_up(self, reason: str) -> None:
        """Never tap on an unknown screen: a button there may spend diamonds."""
        self.failed = True
        path = config.screenshot_dir / "thunder_stuck.png"
        cv2.imwrite(str(path), self.tool.original_screen)
        self.runner.stop(f"{reason}, see {path}")
