import pytest

from autoplay.config import Config
from autoplay.core.vision import Vision
from autoplay.games.thunder_fighter import farm as farm_module
from autoplay.games.thunder_fighter.farm import LOW_POWER_CONFIRM, PLANE_BOTTOM, PLANE_DRAGS, START_TRIES, STUCK_SECONDS, Farm


class FakeTool(Vision):
    def __init__(self, screens):
        super().__init__(scale_factor=0.5)
        self.screens = list(screens)
        self.quit = False
        self.paused = False
        self.clicks = []
        self.swipes = []

    def screencap(self):
        self.set_screen(self.screens.pop(0))
        self.quit = not self.screens

    def click_found(self):
        self.clicks.append(self.get_found_pos_unscaled())

    def click_unscaled(self, x, y):
        self.clicks.append((x, y))

    def swipe(self, x1, y1, x2, y2, duration=None):
        self.swipes.append((x2, y2))


@pytest.fixture
def screens(load_image):
    return {name: load_image(f"thunder_fighter/{name}.png") for name in
            ("map", "stage_39", "map_47", "stage_47", "low_power", "battle", "battle_dark", "results")}


def make_farm(screens, max_plays=25, seconds=1, stage=39):
    """The clock advances by this many seconds each time it is read."""
    times = iter(range(0, 10**6, seconds))
    return Farm(FakeTool(screens), stage, max_plays, sleep=lambda _: None, clock=lambda: next(times))


def test_plays_two_battles(screens):
    s = screens
    one = [s["map"], s["stage_39"], *[s["battle"]] * (PLANE_DRAGS + 2), s["results"], s["results"]]
    farm = make_farm(one * 2 + [s["map"]], max_plays=2)
    farm.run()

    assert farm.plays == 2      # results that are seen twice count once
    assert not farm.failed
    assert farm.tool.swipes == [PLANE_BOTTOM] * PLANE_DRAGS * 2
    node, start, leave = farm.tool.clicks[:3]
    assert node == pytest.approx((535, 1131), abs=3)
    assert start == pytest.approx((450, 1016), abs=3)
    assert leave == pytest.approx((452, 1396), abs=3)


def test_stops_when_the_battle_does_not_start(screens, monkeypatch, tmp_path):
    monkeypatch.setattr(farm_module, "config", Config(screenshot_dir=tmp_path))
    farm = make_farm([screens["stage_39"]] * 20)
    farm.run()
    assert farm.failed
    assert len(farm.tool.clicks) == START_TRIES
    assert (tmp_path / "thunder_stuck.png").exists()


def test_never_taps_an_unknown_screen(screens, monkeypatch, tmp_path):
    monkeypatch.setattr(farm_module, "config", Config(screenshot_dir=tmp_path))
    farm = make_farm([screens["map"] * 0] * 20, seconds=STUCK_SECONDS // 4)
    farm.run()
    assert farm.failed
    assert farm.tool.clicks == farm.tool.swipes == []


def test_plays_stage_47_until_the_stamina_is_used_up(screens, monkeypatch, tmp_path):
    monkeypatch.setattr(farm_module, "config", Config(screenshot_dir=tmp_path))
    s = screens
    one = [s["map_47"], s["stage_47"], s["low_power"], *[s["battle"]] * PLANE_DRAGS, s["results"]]
    offer = s["map"] * 0        # what the game shows without stamina
    farm = make_farm(one * 2 + [s["map_47"], s["stage_47"]] + [offer] * 60, max_plays=0, stage=47)
    farm.run()
    assert farm.plays == 2
    assert "out of stamina" in farm.runner.stop_reason
    assert farm.tool.clicks[0] == pytest.approx((365, 1155), abs=3)
    assert farm.tool.clicks[2] == LOW_POWER_CONFIRM
    assert len(farm.tool.clicks) == 4 * 2 + 2       # nothing on the offer


@pytest.mark.parametrize("stage, other", [(39, "47"), (47, "39")])
def test_does_not_mix_up_stages(screens, stage, other):
    farm = make_farm([screens["map"]], stage=stage)
    names = {"39": ("map", "stage_39"), "47": ("map_47", "stage_47")}[other]
    for name in names:
        farm.tool.set_screen(screens[name])
        assert not farm.tool.find_template_from_screen(farm.templates[f"stage_{stage}_node"])
        assert not farm.tool.find_template_from_screen(farm.templates[f"stage_{stage}_title"])


def test_sees_a_battle_whatever_is_behind_the_pause_button(screens):
    farm = make_farm([screens["map"]])
    for name, screen in screens.items():
        farm.tool.set_screen(screen)
        assert farm._in_battle() == name.startswith("battle"), name
    farm.tool.set_screen(screens["battle"] // 2)        # behind a window
    assert not farm._in_battle()


def test_unknown_stage(screens):
    with pytest.raises(ValueError, match="39"):
        Farm(FakeTool([screens["map"]]), 1, 1)


def test_a_pause_does_not_count_as_stuck(screens):
    farm = make_farm([screens["map"]])
    farm.battle_started_at = farm.last_known_at = 0
    farm.clock = iter([100, 500]).__next__
    farm.tool.paused = True
    farm._sleep(0.1)
    assert farm.last_known_at == farm.battle_started_at == 400
