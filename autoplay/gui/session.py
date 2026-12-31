"""Runs a Tower of Saviors profile in the background, and tells the page how it goes."""
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from cv2.typing import MatLike

from autoplay.config import config
from autoplay.core.logger import Logger
from autoplay.core.runner import Rule
from autoplay.core.vision import Match
from autoplay.games.tos.farm import Farm
from autoplay.games.tos.profile import Profile
from autoplay.gui.labels import RULES

LOG_LINES = 500
PAUSE_STEP = 0.1


class Stopped(Exception):
    """Raised inside the running script, wherever it waits, so that it ends without another tap."""


class Session:
    """One script at a time. The page asks for state(); everything else is a button."""

    def __init__(self, create_tool: Callable[[str], Any], create_farm: Callable[..., Farm] = Farm) -> None:
        self._create_tool = create_tool
        self._create_farm = create_farm
        self._tools: dict[str, Any] = {}
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._farm: Farm | None = None
        self._profile: Profile | None = None
        self.status = "idle"        # idle, starting, running, paused, stopping
        self.error = ""
        self.rule = ""
        self.started_at = 0.0
        self.finished_at = 0.0
        self.history: list[dict] = []
        self.report = ""            # file with the result of this run
        self._play_started = 0.0
        self._plays_seen = 0
        self._screen: MatLike | None = None
        self._matches: list[Match] = []
        self.frame = 0
        self._log: deque[dict] = deque(maxlen=LOG_LINES)
        self._log_count = 0
        Logger.listeners.append(self._add_log)

    # ---- Buttons ----
    def start(self, serial: str, profile: Profile) -> None:
        with self._lock:
            if self.busy:
                raise RuntimeError("已經在執行")
            self._stop.clear()
            self.status, self.error, self.rule = "starting", "", ""
            self.history, self._plays_seen, self.report = [], 0, ""
            self.started_at = self._play_started = time.time()
            self.finished_at = 0.0
            self._farm, self._profile = None, profile
            self._thread = threading.Thread(target=self._run, args=(serial, profile), daemon=True)
            self._thread.start()

    def pause(self) -> None:
        """Takes effect once the current action is done, such as a whole drag of runes."""
        if self._farm and not self._farm.tool.paused:
            self._farm.tool.pause()

    def resume(self) -> None:
        if self._farm and self._farm.tool.paused:
            self._farm.tool.resume()

    def stop(self) -> None:
        with self._lock:
            if self.busy:
                self.status = "stopping"
                self._stop.set()

    def set_limits(self, max_plays: int | None, max_potions: int | None) -> None:
        """Counts from the next time the script looks at them."""
        with self._lock:
            if self._profile and max_plays is not None:
                self._profile = replace(self._profile, max_plays=max_plays)
            if self._profile and max_potions is not None:
                self._profile = replace(self._profile, max_potions=max_potions)
            if self._farm and self._profile:
                self._farm.profile = self._profile

    def capture(self, serial: str) -> None:
        """Look at the emulator while nothing runs."""
        with self._lock:
            if self.busy:
                return      # the script takes screenshots all the time
            tool = self._tool(serial)
            tool.screencap()
            self._show(tool.original_screen, [])

    def save_screenshot(self, label: str = "") -> Path:
        with self._lock:
            screen = self._screen
        if screen is None:
            raise RuntimeError("還沒有截圖")
        name = "".join(letter for letter in label if letter.isalnum() or letter in "_- ").strip().replace(" ", "_")
        folder = config.screenshot_dir / "captures"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{datetime.now():%Y%m%d_%H%M%S_%f}{'_' + name if name else ''}.png"
        path.write_bytes(encode(screen, ".png"))        # cv2.imwrite cannot write Chinese file names
        return path

    # ---- For the page ----
    @property
    def busy(self) -> bool:
        return self.status != "idle"

    def state(self, log_after: int = 0) -> dict:
        with self._lock:
            farm, profile = self._farm, self._profile
            status = "paused" if self.status == "running" and farm and farm.tool.paused else self.status
            return {
                "status": status,
                "error": self.error,
                "needs_user": farm.needs_user if farm and status == "paused" else "",
                # Why it ended by itself, and what the team lacked if that was the reason
                "stop_reason": farm.runner.stop_reason if farm and status == "idle" else "",
                "missing": farm.missing if farm and status == "idle" else [],
                "profile": profile.name if profile else "",
                "plays": farm.plays if farm else 0,
                "potions": farm.potions_used if farm else 0,
                "max_plays": profile.max_plays if profile else 0,
                "max_potions": profile.max_potions if profile else 0,
                "rule": self.rule,
                "stage": RULES[self.rule][0] if self.rule in RULES else "",
                "skill": farm.next_skill if farm else 0,
                "elapsed": round((self.finished_at or time.time()) - self.started_at) if self.started_at else 0,
                "history": self.history[-50:],
                "report": self.report,
                "frame": self.frame,
                "matches": [asdict(match) for match in self._matches],
                "log": [line for line in self._log if line["id"] > log_after],
                "log_id": self._log_count,
            }

    def frame_jpeg(self) -> bytes | None:
        with self._lock:
            screen = self._screen
        return None if screen is None else encode(screen, ".jpg")

    # ---- In the background ----
    def _tool(self, serial: str) -> Any:
        # Kept, because every new one listens to the pause key once more
        if serial not in self._tools:
            self._tools[serial] = self._create_tool(serial)
        return self._tools[serial]

    def _run(self, serial: str, profile: Profile) -> None:
        try:
            tool = self._tool(serial)
            tool.paused = tool.quit = False
            farm = self._create_farm(tool, profile, sleep=self._sleep)
            farm.runner.on_step = self._on_step
            with self._lock:
                self._farm = farm
                assert self._profile is not None
                farm.profile = self._profile        # the limits may have changed while it was starting
                if self.status == "starting":
                    self.status = "running"
            self._sleep(0)
            farm.run()
        except Stopped:
            Logger("gui").info("Stopped")
        except (Exception, SystemExit) as error:        # screencap ends the program when adb fails
            self.error = str(error) if isinstance(error, Exception) and str(error) else "執行中斷，請看紀錄"
            Logger("gui").error(f"{type(error).__name__}: {error}")
        finally:
            with self._lock:
                self._count_plays()
                self.finished_at = time.time()
                self._save_report()
                self.status = "idle"

    def _sleep(self, seconds: float) -> None:
        if self._stop.wait(seconds):
            raise Stopped

    def _on_step(self, rule: Rule | None) -> None:
        if self._stop.is_set():
            raise Stopped
        assert self._farm is not None
        with self._lock:
            self._farm.needs_user = ""      # it goes on; the action that follows may ask again
            if rule:
                self.rule = rule.name
            self._count_plays()
            self._show(self._farm.tool.original_screen, list(self._farm.tool.matches))

    def _count_plays(self) -> None:
        if self._farm and self._farm.plays > self._plays_seen:
            now = time.time()
            self._plays_seen = self._farm.plays
            self.history.append({"play": self._plays_seen, "seconds": round(now - self._play_started), "lost": self._farm.lost})
            self._play_started = now
            self._save_report()     # after every play, so that a crash loses nothing

    def _save_report(self) -> None:
        """Write how the run goes to a file; nothing when it ended before a play was over, unless with an error."""
        if self._profile is None or not (self.history or self.error):
            return
        times = [play["seconds"] for play in self.history]
        plays, lost = len(times), sum(play["lost"] for play in self.history)
        lines = [
            f"# {self._profile.name}：{plays} / {self._profile.max_plays} 場", "",
            f"- 開始：{datetime.fromtimestamp(self.started_at):%Y-%m-%d %H:%M:%S}",
            f"- 總時間：{(self.finished_at or time.time()) - self.started_at:.0f} 秒",
            f"- 平均每場：{sum(times) / plays:.1f} 秒" if plays else "- 平均每場：沒有完成的場次",
            f"- 過關 {plays - lost} 場，失敗 {lost} 場",
            f"- 藥水：{self._farm.potions_used if self._farm else 0} / {self._profile.max_potions} 罐",
            f"- 錯誤：{self.error or '無'}", "", "| 場次 | 秒 | 結果 |", "|---|---|---|",
            *(f"| {play['play']} | {play['seconds']} | {'失敗' if play['lost'] else '過關'} |" for play in self.history),
            "", f"## 紀錄（最後 {LOG_LINES} 行）", "", "```text",
            *(f"{line['time']} [{line['name']}] {line['level']} {line['message']}" for line in self._log), "```", "",
        ]
        path = config.run_dir / f"{datetime.fromtimestamp(self.started_at):%Y%m%d_%H%M%S}_{self._profile.name}.md"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(lines), encoding="utf-8")
            self.report = str(path)
        except OSError as error:        # a full disk must not end the run
            Logger("gui").error(f"Cannot save {path}: {error}")

    def _show(self, screen: MatLike, matches: list[Match]) -> None:
        self._screen, self._matches = screen, matches
        self.frame += 1

    def _add_log(self, name: str, level: str, message: str) -> None:
        with self._lock:
            self._log_count += 1
            self._log.append({"id": self._log_count, "time": f"{datetime.now():%H:%M:%S}", "name": name,
                              "level": level, "message": message})


def encode(image: MatLike, extension: str) -> bytes:
    ok, data = cv2.imencode(extension, np.asarray(image))
    if not ok:
        raise RuntimeError("Cannot encode the screenshot")
    return data.tobytes()
