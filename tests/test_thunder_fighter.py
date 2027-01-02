import cv2
import numpy as np
import pytest

from autoplay.config import Config
from autoplay.core.vision import Vision
from autoplay.games.thunder_fighter import farm as farm_module
from autoplay.games.thunder_fighter.farm import (
    AD_BUTTON, DIAMOND_BUTTON, LOW_POWER_CONFIRM, PLANE_BOTTOM, PLANE_DRAGS, REFILL_CLOSE, START_TRIES, STUCK_SECONDS, Farm, available_stages,
)
from autoplay.games.thunder_fighter.stage_map import TITLE_PAD, TITLE_X, Titles, find_scroll, load_positions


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
            ("map", "stage_39", "map_47", "stage_47", "low_power", "low_power_preset", "battle", "battle_dark", "results", "results_double", "refill", "refill_ad", "boss_56", "elite_38")}


def make_farm(screens, max_plays=25, seconds=1, stage=39, **options):
    """The clock advances by this many seconds each time it is read."""
    times = iter(range(0, 10**6, seconds))
    return Farm(FakeTool(screens), stage, max_plays, sleep=lambda _: None, clock=lambda: next(times), **options)


def test_plays_two_battles(screens):
    s = screens
    one = [s["map"], s["map"], s["stage_39"], *[s["battle"]] * (PLANE_DRAGS + 2), s["results"], s["results"]]
    farm = make_farm(one * 2 + [s["map"]], max_plays=2)
    farm.run()

    assert farm.plays == 2      # results that are seen twice count once
    assert not farm.failed
    assert farm.tool.swipes == [PLANE_BOTTOM] * PLANE_DRAGS * 2
    node, start, leave = farm.tool.clicks[:3]
    assert node == pytest.approx((535, 1149), abs=3)
    assert start == pytest.approx((450, 1016), abs=3)
    assert leave == pytest.approx((452, 1396), abs=3)


def test_leaves_results_that_can_be_doubled_with_an_ad(screens):
    farm = make_farm([screens["battle"]] * PLANE_DRAGS + [screens["results_double"]], max_plays=1)
    farm.run()
    assert farm.plays == 1 and not farm.failed
    assert farm.tool.clicks == [pytest.approx((274, 1396), abs=3)]      # not the ad on the right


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
    one = [s["map_47"], s["map_47"], s["stage_47"], s["low_power"], *[s["battle"]] * PLANE_DRAGS, s["results"]]
    farm = make_farm(one * 2 + [s["map_47"], s["map_47"], s["stage_47"]] + [s["refill"]] * 9, max_plays=0, stage=47)
    farm.run()
    assert farm.plays == 2
    assert farm.runner.stop_reason == "out of stamina" and not farm.failed
    assert farm.tool.clicks[0] == pytest.approx((367, 1175), abs=3)
    assert farm.tool.clicks[2] == LOW_POWER_CONFIRM
    assert len(farm.tool.clicks) == 4 * 2 + 2       # nothing on the offer


@pytest.mark.parametrize("name", ["low_power", "low_power_preset"])
def test_fights_with_low_power(screens, name):
    farm = make_farm([screens[name]])
    farm.run()
    assert farm.tool.clicks == [LOW_POWER_CONFIRM]


def test_looks_again_soon_after_a_press_without_pressing_twice(screens):
    """The windows are still on the next screenshots while they close."""
    s = screens
    farm = make_farm([s["stage_47"]] * 3 + [s["low_power"]] * 3 + [s["stage_47"]] * 3 + [s["battle"]], stage=47)
    now = 0.0
    waits = []

    def sleep(seconds):
        nonlocal now
        now += seconds
        waits.append(seconds)

    farm.clock, farm.sleep = lambda: now, sleep
    farm.run()
    assert farm.tool.clicks == [pytest.approx((450, 1016), abs=3), LOW_POWER_CONFIRM]
    assert max(waits[:9]) <= 0.5


def test_reads_the_stage_of_a_window(screens):
    farm = make_farm([screens["map"]])
    for name, stage in (("stage_39", 39), ("stage_47", 47), ("boss_56", 56), ("map", None), ("results", None)):
        farm.tool.set_screen(screens[name])
        assert farm._read_window() == stage, name


def test_titles_of_all_stages_differ():
    titles = Titles()
    assert sorted(titles.images) == available_stages() == list(range(1, 73))
    for stage, image in titles.images.items():
        screen = cv2.cvtColor(cv2.copyMakeBorder(image, TITLE_PAD, 100, TITLE_X, 100, cv2.BORDER_REPLICATE), cv2.COLOR_GRAY2BGR)
        scores = titles.scores(screen, TITLE_PAD)
        assert max(scores, key=scores.get) == stage
        assert sorted(scores.values())[-2] < scores[stage] - 0.02, stage


def test_closes_the_window_of_another_stage(screens):
    farm = make_farm([screens["stage_47"], screens["boss_56"]], stage=39)
    farm.run()
    assert farm.tool.clicks == [(798, 546), (798, 408)]


@pytest.mark.parametrize("name, stage", [("boss_56", 56), ("elite_38", 38)])
def test_does_not_start_without_attempts(screens, name, stage):
    farm = make_farm([screens[name]] * 3, stage=stage)
    farm.run()
    assert farm.runner.stop_reason == "no attempts left" and not farm.failed
    assert farm.tool.clicks == []


def test_knows_where_every_stage_is(screens):
    """Bosses have no number: 40 is found from its neighbors. 1 and 56 are not on the screen, so it scrolls."""
    farm = make_farm([screens["map"]] * 2, stage=40)
    farm.run()
    (x, y), = farm.tool.clicks
    assert x == pytest.approx(750, abs=3) and 500 < y < 1330
    for stage, direction in ((1, -1), (56, 1)):
        farm = make_farm([screens["map"]] * 2, stage=stage)
        swipes = []
        farm.tool.swipe = lambda x1, y1, x2, y2, duration=None: swipes.append(y2 - y1)
        farm.run()
        assert farm.tool.clicks == [] and len(swipes) == 2      # far away, so without waiting
        assert all(swipe * direction > 0 for swipe in swipes)


def test_a_long_way_on_the_map_is_no_reason_to_give_up(screens, monkeypatch, tmp_path):
    monkeypatch.setattr(farm_module, "config", Config(screenshot_dir=tmp_path))
    farm = make_farm([screens["map"]], stage=64)
    height = farm.positions[64][1]
    scrolls = iter([*range(height - 9000, height - 1000, 110), *[height - 1000] * 100])
    monkeypatch.setattr(farm_module, "find_scroll", lambda stars, positions: next(scrolls))
    farm.tool.set_screen(screens["map"])
    for _ in range(9000 // 110 - 10):
        farm._open_stage()
    assert not farm.failed      # after more than MAP_TRIES screenshots
    for _ in range(farm_module.MAP_TRIES + 11):
        farm._open_stage()
    assert farm.failed          # it does not move any more


def test_stages_that_are_not_known_yet_are_not_taken_for_others():
    """The stars of 66 to 72, when only 64 stages were known: two of them match others by chance."""
    stars = [(191, 1437), (150, 1099), (316, 1005), (674, 861), (317, 836), (468, 746), (752, 611)]
    positions = load_positions()
    assert find_scroll(stars, {stage: place for stage, place in positions.items() if stage <= 64}) is None
    assert find_scroll(stars, positions) == pytest.approx(11607, abs=3)


def test_waits_until_the_map_stands_still(screens):
    moved = np.roll(screens["map"], -40, axis=0)
    moved[1330:1400] = screens["map"][1330:1400]        # the button does not move with the map
    farm = make_farm([moved, screens["map"], moved], stage=39)
    farm.run()
    assert farm.tool.clicks == farm.tool.swipes == []


def test_gives_up_when_the_stage_is_not_found(screens, monkeypatch, tmp_path):
    monkeypatch.setattr(farm_module, "config", Config(screenshot_dir=tmp_path))
    empty = screens["map"].copy()
    empty[230:1330] = 0
    farm = make_farm([empty] * 100)
    farm.run()
    assert farm.failed and farm.runner.stop_reason.startswith("The stage was not found")
    assert farm.tool.clicks == []


def test_sees_a_battle_whatever_is_behind_the_pause_button(screens):
    farm = make_farm([screens["map"]])
    for name, screen in screens.items():
        farm.tool.set_screen(screen)
        assert farm._in_battle() == name.startswith("battle"), name
    farm.tool.set_screen(screens["battle"] // 2)        # behind a window
    assert not farm._in_battle()


def test_unknown_stage(screens):
    with pytest.raises(ValueError, match="1 to 72"):
        Farm(FakeTool([screens["map"]]), 73, 1)


def test_a_pause_does_not_count_as_stuck(screens):
    farm = make_farm([screens["map"]])
    farm.battle_started_at = farm.last_known_at = 0
    farm.clock = iter([100, 500]).__next__
    farm.tool.paused = True
    farm._sleep(0.1)
    assert farm.last_known_at == farm.battle_started_at == 400


def run_refill(s, windows, stage_after=True, **options):
    after = [s["stage_47"], s["battle"], s["battle"]] if stage_after else []
    farm = make_farm([s["stage_47"], *windows, *after], max_plays=0, stage=47, **options)
    farm.run()
    return farm, farm.tool.clicks[1:]


def test_refills_with_an_ad_before_diamonds(screens):
    windows = [screens["refill_ad"]] * 2
    farm, clicks = run_refill(screens, windows, use_ads=True, use_diamonds=True)
    assert clicks[:2] == [AD_BUTTON, REFILL_CLOSE]      # once only, though the window still offers more
    assert len(clicks) == 3 and not farm.refilled       # started; the next time it may refill again
    assert run_refill(screens, windows, use_diamonds=True)[1][:2] == [DIAMOND_BUTTON, REFILL_CLOSE]


def test_refills_with_diamonds_when_no_ad_is_left(screens):
    windows = [screens["refill"]] * 2
    assert run_refill(screens, windows, use_ads=True, use_diamonds=True)[1][:2] == [DIAMOND_BUTTON, REFILL_CLOSE]
    farm, clicks = run_refill(screens, windows, use_ads=True)
    assert clicks == [] and farm.runner.stop_reason == "out of stamina"


def test_does_not_pay_another_price(screens):
    screen = screens["refill"].copy()
    screen[946:986, 268:288] = screen[946:986, 289:309]      # X50 -> X00
    assert np.any(screen != screens["refill"])
    farm, clicks = run_refill(screens, [screen], use_diamonds=True)
    assert clicks == [] and farm.runner.stop_reason == "out of stamina"


def test_does_not_refill_twice_without_a_battle(screens, monkeypatch, tmp_path):
    monkeypatch.setattr(farm_module, "config", Config(screenshot_dir=tmp_path))
    r = screens["refill"]
    farm, clicks = run_refill(screens, [r, r, screens["stage_47"], r, r], use_diamonds=True)
    assert clicks.count(DIAMOND_BUTTON) == 1
    assert farm.runner.stop_reason.startswith("The refill did not work")


def test_closes_a_window_that_the_user_opened(screens):
    farm = make_farm([screens["refill"], *[screens["map_47"]] * 3], stage=47, use_ads=True, use_diamonds=True)
    farm.run()
    assert farm.tool.clicks[0] == REFILL_CLOSE and DIAMOND_BUTTON not in farm.tool.clicks
