"""ScriptTool against a fake adb, so no emulator is needed."""
from types import SimpleNamespace

import pytest

from autoplay.core import script_tool
from autoplay.core.device import DeviceShell
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import load_templates
from autoplay.games.tos import ASSET_DIR

SCREEN = "tos/battle_end.png"


@pytest.fixture
def adb(monkeypatch, load_image):
    """Answers device queries like LdPlayer and records every other command."""
    replies = {"wm size": "Physical size: 1600x900", "dumpsys input | grep SurfaceOrientation": "SurfaceOrientation: 1"}
    state = SimpleNamespace(replies=replies, commands=[])

    def run(self, command, retries=3, interval=1.0):
        if command in replies:
            return replies[command]
        state.commands.append(command)
        return ""

    monkeypatch.setattr(DeviceShell, "run", run)
    monkeypatch.setattr(DeviceShell, "screencap", lambda self: load_image(SCREEN))
    monkeypatch.setattr(script_tool, "choose_adb_device", lambda: SimpleNamespace(serial="fake"))
    monkeypatch.setattr(script_tool, "AdbEventController", lambda *args, **kwargs: None)
    monkeypatch.setattr(script_tool, "kb", SimpleNamespace(
        on_press_key=lambda *args: None, on_release_key=lambda *args: None))
    monkeypatch.setattr(script_tool.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(ScriptTool, "_instance", None)
    return state


@pytest.mark.parametrize("orientation, expected", [
    ("SurfaceOrientation: 1", (900, 1600)),
    ("SurfaceOrientation: 0", (1600, 900)),
    ("", (1600, 900)),      # falls back to the aspect ratio
])
def test_screen_size_follows_orientation(adb, orientation, expected):
    adb.replies["dumpsys input | grep SurfaceOrientation"] = orientation
    assert ScriptTool().get_screen_size() == expected


def test_find_and_click_taps_full_size_coordinates(adb):
    tool = ScriptTool(scale_factor=0.5)
    templates = load_templates(ASSET_DIR, tool.scale_factor)
    tool.screencap()
    assert not tool.find_template_and_click(templates["level_up"])
    assert adb.commands == []
    assert tool.find_template_and_click(templates["play_again"])
    assert adb.commands == ["input tap 740 1460"]


def test_random_offset_stays_inside_the_template(adb):
    tool = ScriptTool(scale_factor=1.0)
    tool.random_offset = True
    tool.found, tool.found_pos, tool.found_size = True, (500, 500), (300, 30)
    for _ in range(200):
        tool.click_found()
    taps = [tuple(map(int, command.split()[2:])) for command in adb.commands]
    assert all(abs(x - 500) <= 100 and abs(y - 500) <= 10 for x, y in taps)


def test_swipe_and_click_in_order(adb):
    tool = ScriptTool()
    tool.swipe(1, 2, 3, 4, duration=0.2)
    tool.click_in_order_unscaled([(1, 2), (3, 4)])
    assert adb.commands == ["input swipe 1 2 3 4 200", "input tap 1 2 && sleep 0.2 && input tap 3 4"]


def test_clicks_can_be_held(adb):
    tool = ScriptTool()
    tool.hold_ms = 100
    tool.click_unscaled(5, 6)
    tool.click_in_order_unscaled([(1, 2), (3, 4)])
    assert adb.commands == ["input swipe 5 6 5 6 100", "input swipe 1 2 1 2 100 && sleep 0.2 && input swipe 3 4 3 4 100"]


def test_template_counts(adb):
    tool = ScriptTool()
    tool.log_template_counts = True
    templates = load_templates(ASSET_DIR, tool.scale_factor)
    tool.screencap()
    tool.find_template_from_screen([templates["level_up"], templates["play_again"]])
    assert tool.template_counts == {"play_again": 1}
