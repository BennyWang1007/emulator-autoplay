import pytest

from autoplay.config import PROJECT_ROOT
from autoplay.core.runner import GameRunner, Rule
from autoplay.core.templates import load_templates
from autoplay.core.vision import Vision


class FakeTool(Vision):
    """Plays back screenshots instead of using a device; the exit key is "pressed" after the last one."""

    def __init__(self, screens=()):
        super().__init__(scale_factor=0.5)
        self.screens = list(screens)
        self.quit = not self.screens
        self.paused = False
        self.clicks = []

    def screencap(self):
        self.set_screen(self.screens.pop(0))
        self.quit = not self.screens

    def click_found(self):
        self.clicks.append(self.get_found_pos_unscaled())


@pytest.fixture
def blank(load_image):
    return load_image("tos/confirm_to_battle.png") * 0


@pytest.fixture
def sleeps():
    return []


def test_plays_a_round_from_real_screenshots(load_image, blank, sleeps):
    templates = load_templates(PROJECT_ROOT / "autoplay/games/tos/assets", 0.5)
    tool = FakeTool([
        load_image("tos/confirm_coleader.png"),
        load_image("tos/prepare_moriarty.png"),
        blank,
        load_image("tos/battle_end.png"),
        load_image("tos/battle_end.png"),
    ])
    plays = []

    def next_round():
        plays.append(1)
        tool.click_found()
        runner.stop("one round is enough")

    runner = GameRunner(tool, [
        Rule("co-leader", templates["confirm_coleader"], wait=0.5),
        Rule("start", [templates["confirm_to_battle"], templates["confirm_to_battle_high"]], wait=5),
        Rule("again", templates["play_again"], action=next_round),
    ], idle_wait=1, sleep=sleeps.append)
    runner.run()

    assert tool.clicks == [(564, 1068), (740, 1480), (740, 1460)]
    assert sleeps == [0.5, 5, 1]        # no wait after stopping
    assert plays == [1]
    assert len(tool.screens) == 1       # stopped before the last screenshot


def test_first_matching_rule_wins(blank, sleeps):
    done = []
    runner = GameRunner(FakeTool([blank]), [
        Rule("no", lambda: False, action=lambda: done.append("no")),
        Rule("disabled", lambda: True, action=lambda: done.append("disabled"), when=lambda: False),
        Rule("first", lambda: True, action=lambda: done.append("first")),
        Rule("second", lambda: True, action=lambda: done.append("second")),
    ], sleep=sleeps.append)
    runner.run()
    assert done == ["first"]


def test_hooks(blank, sleeps):
    calls = []
    GameRunner(
        FakeTool([blank]), [], sleep=sleeps.append,
        on_screen=lambda: calls.append("screen"), idle_action=lambda: calls.append("idle"),
    ).run()
    assert calls == ["screen", "idle"]


def test_does_nothing_while_paused(blank):
    tool = FakeTool([blank])
    tool.paused = True

    def resume(seconds):
        assert len(tool.screens) == 1 or not tool.paused
        tool.paused = False

    GameRunner(tool, [], sleep=resume).run()
    assert tool.screens == []


def test_function_rule_needs_an_action():
    with pytest.raises(ValueError, match="needs an action"):
        GameRunner(FakeTool(), [Rule("bad", lambda: True)])
