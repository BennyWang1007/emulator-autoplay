import atexit
import json
import os
import time
from typing import Final, Literal, Optional

import cv2
import keyboard as kb
import numpy as np
import pyautogui as pg
from cv2.typing import MatLike
from ppadb.device import Device as AdbDevice

from autoplay.config import config
from autoplay.core.device import DeviceShell, choose_adb_device
from autoplay.core.geometry import Box
from autoplay.core.templates import Template
from autoplay.core.touch import AdbEventController
from autoplay.core.vision import Vision

# Debug level constants
DEBUG_LEVEL_DEBUG: Final[Literal["debug"]] = "debug"
DEBUG_LEVEL_INFO: Final[Literal["info"]] = "info"
DEBUG_LEVEL_WARNING: Final[Literal["warning"]] = "warning"
DEBUG_LEVEL_ERROR: Final[Literal["error"]] = "error"

DebugLevel = Literal["debug", "info", "warning", "error"]


def timeit(func):
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        print(f"{func.__name__} took {time.time() - start:.4f} seconds")
        return result
    return wrapper


class ScriptTool(Vision):
    """Everything a script needs: finding templates, clicking, and the pause/exit keys."""
    _instance = None
    debug_level: DebugLevel = "info"

    def __init__(
        self,
        device: AdbDevice | None = None,
        mode: Literal["adb", "screen"] = "adb",
        scale_factor: float = 0.5,
        is_portrait: bool = True
    ) -> None:
        if mode == "adb" and device is None:
            device = self.get_adb_device()
        self.device = device

        assert self.device, "Device must be specified for adb mode"

        super().__init__(scale_factor=scale_factor)
        self.shell = DeviceShell(self.device.serial, self.logger)
        self.default_scan_area: Box = Box(0, 0, 1920, 1080)
        self.is_portrait = self.shell.is_portrait()
        self.device_resolution: tuple[int, int] = self.__get_screen_size_from_device()
        config.screenshot_dir.mkdir(parents=True, exist_ok=True)  # cv2.imwrite fails silently without it
        self.screenshot_path: str = str(config.screenshot_dir / "screenshot.png")
        self.mode = mode
        self.random_offset: bool = False
        # How long a click is held, in ms. Some games miss a tap that is released at once
        self.hold_ms: int = 0
        # Template count logging
        self.log_template_counts: bool = False
        self.template_counts: dict[str, int] = {}
        self.execute_time: float | None = None
        self.template_log_path: str = "template_counts.json"

        self.pause_key = "f8"
        self.exit_key = "f9"
        self.paused = False
        self.quit = False
        self.pause_key_pressed = False
        kb.on_press_key(self.pause_key, self.on_key_press)
        kb.on_press_key(self.exit_key, self.on_key_press)
        kb.on_release_key(self.pause_key, self.on_key_release)

        self.adb_controller = AdbEventController(self.device, android_device="LdPlayer")

    def __get_screen_size_from_device(self) -> tuple[int, int]:
        size = self.shell.physical_size()
        if size is None:
            raise RuntimeError("Failed to get screen size from device")
        return (min(size), max(size)) if self.is_portrait else (max(size), min(size))

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def on_key_press(self, event: kb.KeyboardEvent) -> None:
        if event.name == self.pause_key:
            if not self.pause_key_pressed:
                self.pause_key_pressed = True
                # print("Pause key pressed -> ", end="")
                if self.paused:
                    self.logger.info("Pause key pressed -> Resume")
                    self.resume()
                else:
                    self.logger.info("Pause key pressed -> Pause")
                    self.pause()

        if event.name == self.exit_key:
            self.quit = True

    def on_key_release(self, event):
        if event.name == self.pause_key:
            self.pause_key_pressed = False

    @staticmethod
    def get_adb_device() -> AdbDevice:
        return choose_adb_device()

    @staticmethod
    def register_hotkey(key: str, callback) -> None:
        kb.on_press_key(key, callback)

    def get_screen(self) -> MatLike:
        return self.screen

    def get_screen_size(self) -> tuple[int, int]:
        if self.device_resolution:
            return self.device_resolution
        else:
            raise ValueError("Device resolution not set")

    def set_debug_level(self, level: DebugLevel) -> None:
        self.debug_level = level
        self.logger.set_level(level)

    def set_screen_size(self, width: int, height: int) -> None:
        self.device_resolution = (width, height)
        self.send_command(f"wm size {width}x{height}")

    def screencap(self, save=False, path=None) -> MatLike:
        if self.mode == "adb":
            assert self.device, "Device must be specified for adb mode"
            self.logger.debug("Capturing screen")
            try:
                image = self.shell.screencap()
            except Exception as e:
                self.logger.error(f"Error: {e}")
                exit(1)

        elif self.mode == "screen":
            image = np.array(pg.screenshot())

        else:
            raise ValueError("Invalid mode")

        self.set_screen(image)
        if save:
            if path is None:
                path = self.screenshot_path
            cv2.imwrite(path, self.original_screen)

        return self.screen

    def send_command(self, command: str, retries: int = 3, interval: float = 1.0) -> str:
        """Run a command on the device and return its output, see DeviceShell.run."""
        return self.shell.run(command, retries, interval)

    @staticmethod
    def show_image(image: MatLike, name: str = "image") -> None:
        cv2.namedWindow(name, cv2.WINDOW_NORMAL)
        h, w = image.shape[:2]
        if h > 800:
            image = cv2.resize(image, (w * 800 // h, 800), interpolation=cv2.INTER_LINEAR)
        elif w > 800:
            image = cv2.resize(image, (800, h * 800 // w), interpolation=cv2.INTER_LINEAR)
        cv2.imshow(name, image)
        cv2.waitKey(0)

    def click_unscaled(self, x, y) -> None:
        if self.mode == "adb":
            x, y = int(x), int(y)
            self.logger.debug(f"clicking at {x}, {y} (unscaled)")
            self.send_command(self._tap_command(x, y))
        elif self.mode == "screen":
            pg.click(x, y)
        else:
            raise ValueError("Invalid mode")

    def _tap_command(self, x: int, y: int) -> str:
        if self.hold_ms:
            return f"input swipe {x} {y} {x} {y} {self.hold_ms}"
        return f"input tap {x} {y}"

    def click_in_order_unscaled(self, positions: list[tuple[int, int]]) -> None:
        if self.mode == "adb":
            assert self.device, "Device must be specified for adb mode"
            commands = " && sleep 0.2 && ".join(self._tap_command(x, y) for x, y in positions)
            self.send_command(commands)
        elif self.mode == "screen":
            for x, y in positions:
                pg.click(x, y)
        else:
            raise ValueError("Invalid mode")

    def click(self, x, y) -> None:
        # self.logger.debug(f"clicking at {x}, {y}")
        self.click_unscaled(x // self.scale_factor, y // self.scale_factor)

    def move_route(self, route: list[tuple[int, int]], max_offset: int = 0) -> None:
        self.adb_controller.route_move(route, max_offset=max_offset)

    def click_found(self) -> None:
        if not self.found:
            return

        x, y = self.found_pos
        if self.random_offset and self.found_size is not None:
            x += np.random.randint(-self.found_size[0] // 3, self.found_size[0] // 3)
            y += np.random.randint(-self.found_size[1] // 3, self.found_size[1] // 3)
            # pass

        self.click(x, y)
        # print(f"clicked at {x}, {y}")

    def click_center(self) -> None:
        self.click(self.screen.shape[1] // 2, self.screen.shape[0] // 2)

    def on_template_found(self, template: Template) -> None:
        if self.log_template_counts:
            self._increment_template_count(template)

    def _increment_template_count(self, template: Template) -> None:
        """Increment the count for a found template."""
        name = template.name if template.name else template.path
        self.template_counts[name] = self.template_counts.get(name, 0) + 1

    def set_template_logging(self, enabled: bool, log_path: str | None = None) -> None:
        """Enable or disable template count logging."""
        self.log_template_counts = enabled
        if log_path:
            self.template_log_path = log_path
        if enabled:
            self.__load_template_counts()
            atexit.register(self.__save_template_counts)

    def __load_template_counts(self) -> None:
        """Load existing template counts from JSON file if it exists."""
        if os.path.exists(self.template_log_path):
            try:
                with open(self.template_log_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if 'execute_time' in data:
                        self.execute_time = data['execute_time']
                    if 'template_counts' in data:
                        self.template_counts = data['template_counts']
            except (json.JSONDecodeError, IOError) as e:
                self.logger.warning(f"Failed to load template counts: {e}")
                self.template_counts = {}

    def __save_template_counts(self) -> None:
        """Save template counts to JSON file."""
        data: dict = {'template_counts': self.template_counts}
        if self.execute_time is not None:
            data['execute_time'] = self.execute_time
        try:
            with open(self.template_log_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            self.logger.info(f"Template counts saved to {self.template_log_path}")
        except IOError as e:
            self.logger.error(f"Failed to save template counts: {e}")

    def reset_template_counts(self) -> None:
        """Reset template counts."""
        self.template_counts = {}

    def find_image_and_click(
        self, template: MatLike | list[MatLike],
        scan_area: Box | None = None, rgb: bool = False,
        time_sleep: float = 0.5, print_msg: str | None = None
    ) -> bool:
        if self.find_image_center_from_screen(template, rgb=rgb, scan_area=scan_area):
            self.click_found()
            if print_msg:
                # print(f"{print_msg} found at {self.found_pos}")
                self.logger.debug(f"{print_msg} found at {self.found_pos}")
            time.sleep(time_sleep)
            return True
        return False

    def find_template_and_click(self, template: Template | list[Template],
                                time_sleep: float = 0.5) -> bool:
        if (
            not isinstance(template, Template)
            and not (
                isinstance(template, list) and isinstance(template[0], Template)
            )
        ):
            raise ValueError("Invalid template")
        # to list
        if not isinstance(template, list):
            template = [template]
        if self.find_template_from_screen(template):
            self.click_found()
            if name := template[self.last_found_index].name:
                self.logger.debug(f"{name} found at {self.found_pos}")
            time.sleep(time_sleep)
            return True
        return False

    def pause(self) -> None:
        self.paused = True
        self.logger.info("Paused")

    def resume(self) -> None:
        self.paused = False
        self.logger.info("Resumed")

    def load_template(self, path: str, scan_area: Box | None = None,
                      name: str | None = None, rgb: bool = False) -> Template:
        assert os.path.exists(path), f"{path} not found"
        if name is None:
            name = os.path.basename(path).split('.')[0].split('_')[0]
        return Template(path, scan_area, name, self.scale_factor, rgb)

    def swipe(self, x1, y1, x2, y2, duration: Optional[float] = None) -> None:
        """
        Performs a swipe gesture from one point to another.
        Args:
            x1 (int): The x-coordinate of the starting point.
            y1 (int): The y-coordinate of the starting point.
            x2 (int): The x-coordinate of the ending point.
            y2 (int): The y-coordinate of the ending point.
            duration (Optional[float]): The duration of the swipe in seconds. If None, the swipe is performed instantly.
                Only applicable in "adb" mode where it is converted to milliseconds.
        Returns:
            None
        Raises:
            ValueError: If the mode is neither "adb" nor "screen".
        Notes:
            - In "adb" mode, sends an Android input swipe command via ADB.
            - In "screen" mode, simulates a mouse swipe using pyautogui.
        """
        if self.mode == "adb":
            if duration is None:
                self.send_command(f"input swipe {x1} {y1} {x2} {y2}")
            else:
                self.send_command(f"input swipe {x1} {y1} {x2} {y2} {int(duration * 1000)}")
            return

        if self.mode == "screen":
            pg.moveTo(x1, y1)
            pg.mouseDown()
            if duration is not None:
                time.sleep(duration)
            pg.moveTo(x2, y2)
            pg.mouseUp()
            return

        raise ValueError("Invalid mode")
