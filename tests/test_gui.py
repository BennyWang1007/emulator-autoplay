"""The page that runs Tower of Saviors profiles, without an emulator."""
import runpy
import time
from pathlib import Path

import pytest

pytest.importorskip("flask")

from autoplay.config import PROJECT_ROOT, Config
from autoplay.core.logger import Logger
from autoplay.games.tos.farm import Farm
from autoplay.games.tos.profile import available_profiles, load_profile
from autoplay.gui import session as session_module
from autoplay.gui.labels import RULES, STAGES
from autoplay.gui.server import create_app
from autoplay.gui.session import Session
from test_tos_farm import BATTLE, PREPARE, SLIFER, TERRY, FakeAnalyzer, FarmTool

HEADERS = {"X-Autoplay": "1"}


class EndlessTool(FarmTool):
    """Shows the same screen forever and never presses the exit key."""

    def screencap(self):
        time.sleep(0.005)
        self.set_screen(self.screens[0])

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False


@pytest.fixture
def tool(load_image):
    tool = EndlessTool([load_image(PREPARE)])
    tool.quit = False
    return tool


@pytest.fixture
def session(tool, monkeypatch, tmp_path):
    monkeypatch.setattr(Logger, "listeners", [])
    monkeypatch.setattr(session_module, "config", Config(screenshot_dir=tmp_path, run_dir=tmp_path / "runs"))

    def create_farm(tool, profile, sleep):
        return Farm(tool, profile, FakeAnalyzer(), sleep=lambda seconds: sleep(min(seconds, 0.01)))
    session = Session(lambda serial: tool, create_farm)
    yield session
    session.stop()
    wait(lambda: not session.busy)


@pytest.fixture
def client(session):
    return create_app(session).test_client()


def wait(condition, seconds=5):
    end = time.time() + seconds
    while not condition():
        assert time.time() < end, "took too long"
        time.sleep(0.01)


def start(client, **changes):
    body = {"profile": TERRY, "device": "fake", "max_plays": 3, "max_potions": 0, **changes}
    return client.post("/api/start", json=body, headers=HEADERS)


def test_every_rule_has_a_label():
    for name in available_profiles():
        farm = Farm(FarmTool(), load_profile(name), FakeAnalyzer())
        assert {rule.name for rule in farm.runner.rules} <= RULES.keys()
    assert {stage for stage, _ in RULES.values()} <= STAGES.keys()


def test_runs_pauses_and_stops(client, session, tool, load_image):
    assert start(client).status_code == 200
    wait(lambda: session.state()["rule"] == "start battle")
    state = client.get("/api/state").json
    assert (state["status"], state["profile"], state["max_plays"], state["stage"]) == ("running", TERRY, 3, "prepare")
    assert any(match["name"].startswith("confirm_to_battle") and match["score"] > 0.85 for match in state["matches"])
    assert client.get("/api/frame.jpg").data[:2] == b"\xff\xd8"
    assert start(client).status_code == 409         # one at a time

    client.post("/api/pause", headers=HEADERS)
    assert client.get("/api/state").json["status"] == "paused"
    client.post("/api/resume", headers=HEADERS)
    assert client.get("/api/state").json["status"] == "running"

    client.post("/api/stop", headers=HEADERS)
    wait(lambda: not session.busy)
    taps = len(tool.clicks)
    time.sleep(0.05)
    assert len(tool.clicks) == taps
    assert client.get("/api/state").json["error"] == ""


def test_limits_change_while_it_runs(client, session, tool, load_image):
    start(client)
    wait(lambda: session.state()["rule"] == "start battle")
    assert client.post("/api/limits", json={"max_plays": 1}, headers=HEADERS).status_code == 200
    for screen in ("tos/battle_end.png", PREPARE):
        tool.screens = [load_image(screen)]
        wait(lambda: not session.busy or session.state()["rule"] == "play again")
    wait(lambda: not session.busy)
    state = session.state()
    assert (state["plays"], state["max_plays"], state["max_potions"]) == (1, 1, 0)
    assert [play["play"] for play in state["history"]] == [1]
    report = Path(state["report"]).read_text(encoding="utf-8")
    assert f"# {TERRY}：1 / 1 場" in report
    assert "| 1 | 0 | 過關 |" in report and "Start battle 1/3" in report


def test_tells_when_the_user_is_needed(client, session, tool, load_image, monkeypatch):
    monkeypatch.setattr("autoplay.games.tos.farm.show_emulator", lambda: None)
    tool.screens = [load_image("tos/raid_bag_full.png")]
    start(client, profile=SLIFER)
    wait(lambda: session.state()["needs_user"])
    assert session.state()["status"] == "paused"
    assert session.state()["needs_user"] == "The bag is full"
    tool.screens = [load_image(BATTLE)]
    client.post("/api/resume", headers=HEADERS)
    assert session.state()["needs_user"] == ""
    wait(lambda: session._farm.needs_user == "")        # nor when the user pauses it later


def test_tells_what_the_team_lacks(client, session, tool, load_image):
    tool.screens = [load_image("tos/raid_prepare_wrong_team.png")]
    create_farm = session._create_farm

    def with_wrong_team(*arguments, **options):
        farm = create_farm(*arguments, **options)
        farm.analyzer.missing = {farm.profile.leader}
        return farm
    session._create_farm = with_wrong_team
    start(client, profile="討伐戰_帝釋天")
    wait(lambda: not session.busy)
    state = session.state()
    assert (state["stop_reason"], state["missing"], state["plays"]) == ("wrong team", ["leader 帝釋天"], 0)
    assert tool.clicks == []


def test_main_opens_the_page_unless_told_otherwise(monkeypatch):
    calls = []
    monkeypatch.setattr("autoplay.__main__.main", calls.append)
    for arguments in ([], ["tos", "--team"]):
        monkeypatch.setattr("sys.argv", ["main.py", *arguments])
        runpy.run_path(str(PROJECT_ROOT / "main.py"), run_name="__main__")
    assert calls == [["gui"], ["tos", "--team"]]


def test_the_exe_carries_no_screenshots():
    """assets/screenshots holds private information and is not in git, so its whole parent must not be packed."""
    spec = (PROJECT_ROOT / "autoplay.spec").read_text(encoding="utf-8")
    assert '{tos}/assets/*.png' in spec
    assert '{tos}/assets"' not in spec.replace(', f"{tos}/assets")', "")


def test_shows_why_it_ended(client, session, monkeypatch):
    monkeypatch.setattr(session, "_create_tool", lambda serial: (_ for _ in ()).throw(RuntimeError("no emulator")))
    start(client)
    wait(lambda: not session.busy)
    assert session.state()["error"] == "no emulator"
    assert "- 錯誤：no emulator" in Path(session.state()["report"]).read_text(encoding="utf-8")


def test_log_only_has_what_is_new(client, session):
    Logger("tos").warning("first")
    seen = client.get("/api/state").json["log_id"]
    Logger("tos").info("second")
    log = client.get(f"/api/state?log={seen}").json["log"]
    assert [(line["name"], line["level"], line["message"]) for line in log] == [("tos", "INFO", "second")]


def test_saves_the_screen(client, tmp_path):
    assert client.post("/api/screenshot", json={}, headers=HEADERS).status_code == 409
    client.post("/api/capture", json={"device": "fake"}, headers=HEADERS)
    assert client.post("/api/screenshot", json={"label": "../疲憊 1"}, headers=HEADERS).status_code == 200
    (path,) = (tmp_path / "captures").iterdir()
    assert path.name.endswith("_疲憊_1.png")
    assert path.read_bytes().startswith(b"\x89PNG")


@pytest.mark.parametrize("name", available_profiles())
def test_describes_every_profile(client, name):
    data = client.get(f"/api/profiles/{name}").json
    assert data["coleader"] in data["cards"]
    assert all(skill["card"] in data["cards"] for skill in data["skills"] if skill["card"])


@pytest.mark.parametrize("changes, status", [
    ({"profile": "../secret"}, 404), ({"profile": None}, 404), ({"device": ""}, 400),
    ({"max_plays": 0}, 400), ({"max_plays": "5"}, 400), ({"max_potions": -1}, 400),
])
def test_refuses_wrong_settings(client, session, changes, status):
    assert start(client, **changes).status_code == status
    assert not session.busy


def test_other_sites_cannot_use_it(client):
    assert client.post("/api/stop").status_code == 403
    assert client.get("/api/state", headers={"Host": "evil.example"}).status_code == 403
    assert client.get("/").status_code == 200
