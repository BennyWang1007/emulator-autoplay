import atexit
import json
import os
import subprocess
import time
# import win32con
# import win32gui
# import win32ui

from typing import Literal, Optional, Final

import cv2
import numpy as np
import pyautogui as pg
import keyboard as kb

from cv2.typing import MatLike
from ppadb.client import Client as AdbClient
from ppadb.device import Device as AdbDevice

from autoplay.config import config
from utils import Logger
from adb_event_controller import AdbEventController

# LOGGING = True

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


class Box:
    __slots__ = ["x1", "y1", "x2", "y2", "width", "height"]

    def __init__(self, x1: int, y1: int, x2: int, y2: int, width_height: bool = False) -> None:
        """
        x1, y1: left up corner
        x2, y2: right down corner
        width_height: if True, x2, y2 are width and height
        """
        if width_height:
            assert x2 > 0 and y2 > 0
            self.x1, self.y1, self.x2, self.y2 = x1, y1, x1 + x2, y1 + y2
            self.width, self.height = x2, y2
        else:
            assert x1 < x2 and y1 < y2
            self.x1, self.y1, self.x2, self.y2 = x1, y1, x2, y2
            self.width, self.height = x2 - x1, y2 - y1

    def left_up(self) -> tuple[int, int]:
        return self.x1, self.y1

    def left_down(self) -> tuple[int, int]:
        return self.x1, self.y2

    def right_up(self) -> tuple[int, int]:
        return self.x2, self.y1

    def right_down(self) -> tuple[int, int]:
        return self.x2, self.y2

    def contains(self, x: int, y: int) -> bool:
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2

    def copy(self) -> "Box":
        return Box(self.x1, self.y1, self.x2, self.y2)

    def scale(self, factor: float) -> "Box":
        return Box(int(self.x1 * factor), int(self.y1 * factor), int(self.x2 * factor), int(self.y2 * factor))

    def scale_up(self, factor: float) -> "Box":
        return Box(self.x1, self.y1, int(self.x2 * factor), int(self.y2 * factor))

    def expand(self, dx: int, dy: int) -> "Box":
        box = Box(self.x1 - dx, self.y1 - dy, self.x2 + dx, self.y2 + dy)
        if box.x1 < 0:
            box.x1 = 0
        if box.y1 < 0:
            box.y1 = 0
        return box

    def restrict(self, x1: int, y1: int, x2: int, y2: int) -> "Box":
        # print(
        #     f"({self.x1}, {self.y1}, {self.x2}, {self.y2}) by ({x1}, {y1}, {x2}, {y2}) -> "
        #     f"({max(self.x1, x1)}, {max(self.y1, y1)}), ({min(self.x2, x2)}, {min(self.y2, y2)})",
        #     flush=True
        # )
        return Box(max(self.x1, x1), max(self.y1, y1), min(self.x2, x2), min(self.y2, y2))

    def __repr__(self) -> str:
        return f"Box({self.x1}, {self.y1}, {self.x2}, {self.y2})"


class Template:
    def __init__(
        self, path_or_img: str | MatLike, scan_area: Box | None = None,
        name: str | None = None, scale_factor: float = 1.0, rgb: bool = False
    ) -> None:
        self.rgb = rgb
        self.scale_factor = scale_factor
        if isinstance(path_or_img, str):
            if not os.path.exists(path_or_img):
                raise FileNotFoundError(f"{path_or_img} not found")
            img = cv2.imread(path_or_img)
            assert img is not None, f"Failed to read image from {path_or_img}"
            self.template: MatLike = img
            self.path = path_or_img
        else:
            self.template = path_or_img
            self.path = name if name else "unknown"
        self.scan_area = scan_area
        self.name = name
        # to gray scale
        if not rgb:
            self.template = cv2.cvtColor(self.template, cv2.COLOR_BGR2GRAY)
        # scale
        if scale_factor != 1.0:
            new_width = int(self.template.shape[1] * scale_factor)
            new_height = int(self.template.shape[0] * scale_factor)
            self.template = cv2.resize(
                self.template,
                (new_width, new_height),
                interpolation=cv2.INTER_LINEAR,
            )
        self.width, self.height = self.template.shape[1], self.template.shape[0]

    def __repr__(self) -> str:
        return f"Template({self.path})"

    def __str__(self) -> str:
        return self.path


class ScriptTool:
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

        self.logger = Logger(__name__)

        self.threshold: float = 0.85
        self.default_scan_area: Box = Box(0, 0, 1920, 1080)
        # self.device_resolution: tuple = (900, 1600)
        # self.is_portrait: bool = is_portrait
        self.is_portrait = self.__is_device_portrait()
        self.device_resolution: tuple[int, int] = self.__get_screen_size_from_device()
        self.screenshot_path: str = str(config.screenshot_dir / "screenshot.png")
        self.original_screen: MatLike
        self.screen: MatLike
        self.screen_gray: MatLike
        self.mode = mode
        self.found: bool = False
        self.found_pos: tuple[int, int] = (0, 0)
        self.found_size: tuple[int, int] = (0, 0)
        self.scale_factor: float = scale_factor
        self.random_offset: bool = False
        self.loose_area_search: bool = False

        self.last_found_index: int = -1
        self.last_found_template: Template | None = None

        # Template count logging
        self.log_template_counts: bool = False
        self.template_counts: dict[str, int] = {}
        self.execute_time: float | None = None
        self.template_log_path: str = "template_counts.json"

        # self.screencap_process: subprocess.Popen = subprocess.Popen(
        #     ["adb", "shell"],
        #     stdin=subprocess.PIPE,
        #     stdout=subprocess.PIPE
        # )
        self.device_shell: subprocess.Popen = subprocess.Popen(
            ["adb", "-s", self.device.serial, "shell"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE
        )

        self.input_shell: subprocess.Popen = subprocess.Popen(
            ["adb", "-s", self.device.serial, "shell"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE
        )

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
        assert self.device, "Device must be specified for adb mode"
        output = self.send_command("wm size", retries=3, interval=1.0)
        # print(f"wm size output: {output}")
        if "Physical size:" in output:
            size_str = output.split("Physical size:")[1].strip()
            width, height = map(int, size_str.split("x"))
            # return width, height
            if self.is_portrait:
                return min(width, height), max(width, height)
            else:
                return max(width, height), min(width, height)
        else:
            raise RuntimeError("Failed to get screen size from device")

    def __is_device_portrait(self) -> bool:
        """
        Check if the device is in portrait mode using ADB command.
        Returns:
            bool: True if the device is in portrait mode, False otherwise.
        """
        # Execute the ADB command to get the SurfaceOrientation
        output = self.send_command("dumpsys input | grep SurfaceOrientation", retries=2, interval=0.5)

        # For different Android versions, the output may contain "SurfaceOrientation: 0" or similar.
        # Usually 0 or 2 is portrait, 1 or 3 is landscape
        # But in LdPlayer, the 1, 3 is portrait, 0, 2 is landscape
        if "SurfaceOrientation" in output:
            is_portrait = False
            try:
                # Parse the orientation value
                for line in output.splitlines():
                    if "SurfaceOrientation" in line:
                        orientation = int(line.split(":")[-1].strip())
                        if orientation in [1, 3]:
                            is_portrait = True
                return is_portrait
            except Exception:
                pass

        # If we cannot parse the SurfaceOrientation, fallback to aspect ratio check
        self.logger.warning("Could not parse SurfaceOrientation precisely, falling back to aspect ratio.")
        size_output = self.send_command("wm size")
        if "Physical size:" in size_output:
            size_str = size_output.split("Physical size:")[1].strip()
            width, height = map(int, size_str.split("x"))
            return width <= height  # If width is less than or equal to height, it's portrait

        return True  # Default to portrait if all else fails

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
        devices: list[AdbDevice]
        logger = Logger(__name__)
        try:
            adb = AdbClient(host='127.0.0.1', port=5037)
            devices = adb.devices()
        except RuntimeError:
            # print('ADB server not running, retrying...')
            logger.warning('ADB server not running, retrying...')
            os.system('adb devices')
            time.sleep(2)
            adb = AdbClient(host='127.0.0.1', port=5037)
            devices = adb.devices()

        if len(devices) == 0:
            # print('Devices not found')
            raise RuntimeError('No devices found')

        if len(devices) == 1:
            # print(f"Device found: {devices[0].serial}")
            logger.info(f"Device found: {devices[0].serial}")
            return devices[0]
        else:
            print("Multiple devices found, please select one")
            for i, device in enumerate(devices):
                print(f"{i}: {device.serial}")
            index = int(input("Enter the index of the device: "))
            return devices[index]

    @staticmethod
    def getBoundary(bound_path1, bound_path2) -> list:
        image1 = cv2.imread(bound_path1)
        image2 = cv2.imread(bound_path2)

        assert image1 is not None, f"Image not found: {bound_path1}"
        assert image2 is not None, f"Image not found: {bound_path2}"

        x1, y1 = find_image_center_from_screen(image1)
        x2, y2 = find_image_center_from_screen(image2)

        if x1 is not None and x2 is not None:
            x1 -= image1.shape[1] // 2 - 1
            y1 -= image1.shape[0] // 2 - 1
            x2 += image2.shape[1] // 2 - 1
            y2 += image2.shape[0] // 2 - 1
            return [x1, y1, x2, y2]

        return [None] * 4

    @staticmethod
    def register_hotkey(key: str, callback) -> None:
        kb.on_press_key(key, callback)

    def get_found_pos(self) -> tuple[int, int]:
        return self.found_pos

    def get_found_pos_unscaled(self) -> tuple[int, int]:
        return int(self.found_pos[0] / self.scale_factor), int(self.found_pos[1] / self.scale_factor)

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

            # catch the error: "PermissionError: [WinError 5] 存取被拒。"
            try:
                self.screencap_process = subprocess.Popen(
                    ["adb", "-s", self.device.serial, "exec-out", "screencap", "-p"],
                    stdout=subprocess.PIPE
                )
                # # self.screencap_process.stdin.write(b"adb exec-out screencap -p\n")
                assert self.screencap_process.stdout is not None
                pic = self.screencap_process.stdout.read()
                pic_buf: MatLike = np.frombuffer(pic, np.uint8)
                img = cv2.imdecode(pic_buf, cv2.IMREAD_COLOR)
                assert img is not None, "Failed to decode image from screencap"
                self.screen = img

            except Exception as e:
                self.logger.error(f"Error: {e}")
                exit(1)

            # self.screen = cv2.imdecode(np.frombuffer(self.device.screencap(), np.uint8), cv2.IMREAD_COLOR)

        elif self.mode == "screen":
            self.screen = np.array(pg.screenshot())

        else:
            raise ValueError("Invalid mode")

        self.original_screen = self.screen.copy()
        if save:
            # cv2.imwrite(self.screenshot_path, self.original_screen)
            if path is None:
                path = self.screenshot_path
            cv2.imwrite(path, self.original_screen)

        self.process_screen()
        return self.screen

    def send_command(self, command: str, retries: int = 3, interval: float = 1.0) -> str:
        """
        Send ADB command to the device and return the output.
        Args:
            command (str): The ADB command to send.
            retries (int): Number of times to retry if the command fails.
            interval (float): Time in seconds to wait between retries.
        Returns:
            str: The output of the ADB command.
        """
        # assert self.input_shell.stdin is not None
        # self.input_shell.stdin.write(f"{command}\n".encode())
        # self.input_shell.stdin.flush()

        # print(f"executing command: adb -s {self.device.serial} shell {command}")

        assert self.device, "Device must be specified for adb mode"

        full_cmd = f"adb -s {self.device.serial} shell \"{command}\""

        for attempt in range(1, retries + 1):
            try:
                # use subprocess.run to execute the command and capture output
                result = subprocess.run(
                    full_cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    check=True
                )
                if result.stderr is not None and result.stderr.strip():
                    self.logger.warning(f"Command {command} executed with warnings: {result.stderr.strip()}")
                if result.stdout is None:
                    self.logger.warning(f"Command {command} executed but no output was returned.")
                    return ""
                return result.stdout.strip()

            except subprocess.CalledProcessError as e:
                error_message = e.stderr.strip() if e.stderr else str(e)
                self.logger.warning(f"Command failed (Attempt {attempt}/{retries}): {error_message}")
                if attempt == retries:
                    self.logger.error(f"All {retries} attempts failed for command: {command}")
                    raise RuntimeError(f"ADB command failed after {retries} retries: {e}")
                time.sleep(interval)
            except Exception as e:
                self.logger.error(f"Unexpected error during command execution: {e}")
                raise e

        return ""  # This line should never be reached due to the raise in the loop

    def process_screen(self) -> None:
        new_width = int(self.original_screen.shape[1] * self.scale_factor)
        new_height = int(self.original_screen.shape[0] * self.scale_factor)
        self.screen = cv2.resize(
            self.original_screen,
            (new_width, new_height),
            interpolation=cv2.INTER_LINEAR,
        )
        self.screen_gray = cv2.cvtColor(self.screen, cv2.COLOR_BGR2GRAY)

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
            self.send_command(f"input tap {x} {y}")
        elif self.mode == "screen":
            pg.click(x, y)
        else:
            raise ValueError("Invalid mode")

    def click_in_order_unscaled(self, positions: list[tuple[int, int]]) -> None:
        if self.mode == "adb":
            assert self.device, "Device must be specified for adb mode"
            commands = " && sleep 0.2 && ".join(f"input tap {x} {y}" for x, y in positions)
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

    def find_image_center(self, image: MatLike, templates: MatLike | list[MatLike],
                          scan_area: Box | None = None, init_found: bool = True, rgb: bool = False) -> bool:

        if init_found:
            self.found = False

        if self.screen is None:
            return False

        if not isinstance(templates, list):
            templates = [templates]

        if scan_area is not None:
            if self.loose_area_search:
                scan_area = scan_area.expand(104, 104)
                scan_area = scan_area.restrict(0, 0, self.original_screen.shape[1], self.original_screen.shape[0])
            scan_area = scan_area.scale(self.scale_factor)
            for template in templates:
                if scan_area.width < template.shape[1] or scan_area.height < template.shape[0]:
                    # print("Invalid scan area: ", f'{scan_area=}', f'{template.shape=}')
                    self.logger.error(f"Invalid scan area: {scan_area=}, {template.shape=}")
                    return False
            image = image[scan_area.y1:scan_area.y2, scan_area.x1:scan_area.x2]
            # print(f"{image.shape=}")
        else:
            scan_area = Box(0, 0, image.shape[1], image.shape[0])

        # show scan area
        # new_image = image.copy()
        # cv2.rectangle(new_image, scan_area.left_up(), scan_area.right_down(), (0, 255, 0), 2)
        # self.show_image(new_image, "scan area")

        # cv2.imshow("image", image)
        # cv2.imshow("template", templates[0])
        # cv2.waitKey(0)

        if rgb:
            for template in templates:
                channels_image = cv2.split(image)
                channels_template = cv2.split(template)
                positions = []

                for img_ch, tmpl_ch in zip(channels_image, channels_template):
                    if not self.find_image_center(img_ch, tmpl_ch, init_found=False):
                        return False
                    positions.append(self.found_pos)

                self.found = True
                self.found_pos = (
                    sum(pos[0] for pos in positions) // 3 + scan_area.x1,
                    sum(pos[1] for pos in positions) // 3 + scan_area.y1
                )
                self.found_size = template.shape[1], template.shape[0]
                # print(f"found at {self.found_pos} with template shape {template.shape}")
                return True
            return False

        # gray scale
        for template in templates:
            result = cv2.matchTemplate(image, template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            # print(f"{max_val=}")
            if max_val > self.threshold:
                self.found = True
                self.found_pos = (
                    max_loc[0] + template.shape[1] // 2 + scan_area.x1,
                    max_loc[1] + template.shape[0] // 2 + scan_area.y1
                )
                self.found_size = template.shape[1], template.shape[0]
                # print(f"found at {self.found_pos} with template shape {template.shape}")

                return True
        return False

    # @timeit
    def find_image_center_from_screen(self, template: MatLike | list[MatLike],
                                      scan_area: Box | None = None, rgb: bool = False) -> bool:
        return self.find_image_center(
            self.screen if rgb else self.screen_gray, template,
            scan_area=scan_area, init_found=True, rgb=rgb
        )

    def find_template_from_screen(self, template: Template | list[Template]) -> bool:
        """
        Return True if found, False otherwise.\n
        Store the index of the found template to self.last_found_index
        """
        if not isinstance(template, list):
            found = self.find_image_center_from_screen(template.template, scan_area=template.scan_area, rgb=template.rgb)
            if found and self.log_template_counts:
                self._increment_template_count(template)
            return found
        for i, t in enumerate(template):
            if self.find_image_center_from_screen(t.template, scan_area=t.scan_area, rgb=t.rgb):
                self.last_found_index = i
                if self.log_template_counts:
                    self._increment_template_count(t)
                return True
        return False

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


"""
the following functions are not used in the script
and will be removed in the future
"""


def clickOnScreen(x, y):
    """
    click on the screen at (x, y)
    """
    pg.moveTo(x, y)
    pg.mouseDown()
    time.sleep(0.05)
    pg.mouseUp()


def keyPress(key):
    pg.press(key)


# def background_screenshot(hwnd, width, height, filename="screenshot.bmp"):
#     wDC = win32gui.GetWindowDC(hwnd)
#     dcObj=win32ui.CreateDCFromHandle(wDC)
#     cDC=dcObj.CreateCompatibleDC()
#     dataBitMap = win32ui.CreateBitmap()
#     dataBitMap.CreateCompatibleBitmap(dcObj, width, height)
#     cDC.SelectObject(dataBitMap)
#     cDC.BitBlt((0,0),(width, height) , dcObj, (0,0), win32con.SRCCOPY)
#     dataBitMap.SaveBitmapFile(cDC, filename)
#     dcObj.DeleteDC()
#     cDC.DeleteDC()
#     win32gui.ReleaseDC(hwnd, wDC)
#     win32gui.DeleteObject(dataBitMap.GetHandle())

# def background_screenshot2(hwnd, filename="screenshot.bmp"):
#     wDC = win32gui.GetWindowDC(hwnd)
#     dcObj=win32ui.CreateDCFromHandle(wDC)
#     width, height = win32gui.GetClientRect(hwnd)[2:]
#     cDC=dcObj.CreateCompatibleDC()
#     dataBitMap = win32ui.CreateBitmap()
#     dataBitMap.CreateCompatibleBitmap(dcObj, width, height)
#     cDC.SelectObject(dataBitMap)
#     cDC.BitBlt((0,0),(width, height) , dcObj, (0,0), win32con.SRCCOPY)
#     dataBitMap.SaveBitmapFile(cDC, filename)
#     dcObj.DeleteDC()
#     cDC.DeleteDC()
#     win32gui.ReleaseDC(hwnd, wDC)
#     win32gui.DeleteObject(dataBitMap.GetHandle())

DEFAULT_TRHESHOLD = 0.85
DEFAULT_BOUNDING_BOX = [0, 0, 1920, 1080]

DEVICE_RESOLUTION = (900, 1600)
# WINDOW_SIZE = (554, 986)  # window size when capping template
WINDOW_SIZE = (546, 984)  # window size when capping template

SCREENSHOT_PATH = str(config.screenshot_dir / "screenshot.png")


def pos2adb(x, y):
    """
    convert screen position to adb position
    """
    return x * DEVICE_RESOLUTION[0] // WINDOW_SIZE[0], y * DEVICE_RESOLUTION[1] // WINDOW_SIZE[1]


def get_adb_device() -> AdbDevice:
    devices: list[AdbDevice]
    try:
        adb = AdbClient(host='127.0.0.1', port=5037)
        devices = adb.devices()
    except RuntimeError:
        print('ADB server not running, retrying...')
        subprocess.run(['adb', 'devices'])
        time.sleep(2)
        adb = AdbClient(host='127.0.0.1', port=5037)
        devices = adb.devices()

    if len(devices) == 0:
        print('Devices not found')
        raise RuntimeError('No devices found')

    print(f'{devices=}')
    return devices[0]


def find_image_center(image: MatLike, template: Template | MatLike, similarity_threshold: float = DEFAULT_TRHESHOLD):
    """
    return the center of the first match, if not found, return None, None
    """
    template_img = template.template if isinstance(template, Template) else template
    assert image.shape[0] >= template_img.shape[0] and image.shape[1] >= template_img.shape[1]
    # cv2.imshow("image", image)
    # cv2.imshow("template", template_img)
    # cv2.waitKey(0)
    result = cv2.matchTemplate(image, template_img, cv2.TM_CCOEFF_NORMED)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

    if max_val > similarity_threshold:
        return max_loc[0] + template_img.shape[1] / 2, max_loc[1] + template_img.shape[0] / 2
    else:
        return None, None


# find image from screen (gray scale)
def find_image_center_from_screen(
    template: MatLike, similarity_threshold: float = DEFAULT_TRHESHOLD, bounding_box=None
):
    # Convert images to grayscale
    template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
    screen = pg.screenshot()
    screen_gray = cv2.cvtColor(np.array(screen), cv2.COLOR_RGB2GRAY)

    x, y = find_image_center(screen_gray, template_gray, similarity_threshold)
    if bounding_box is not None and (
        x < bounding_box[0] or x > bounding_box[2] or
        y < bounding_box[1] or y > bounding_box[3]
    ):
        return None, None
    # bounding box exists and the center is within the box
    return x, y


# find image from screen (RGB)
def findImageCenterFromScreen_rgb(template, similarity_threshold=DEFAULT_TRHESHOLD, bounding_box=None):

    # split RGB to 3 channels
    template_r, template_g, template_b = cv2.split(template)
    input_rgb = pg.screenshot()
    input_r, input_g, input_b = cv2.split(np.array(input_rgb))

    # find center of each channel
    x_r, y_r = find_image_center(template_r, input_r, similarity_threshold)
    x_g, y_g = find_image_center(template_g, input_g, similarity_threshold)
    x_b, y_b = find_image_center(template_b, input_b, similarity_threshold)

    if x_r is None or x_g is None or x_b is None or y_r is None or y_g is None or y_b is None:
        return None, None

    # all channels are found
    x, y = (x_r + x_g + x_b) // 3, (y_r + y_g + y_b) // 3
    if bounding_box is not None and (
        x < bounding_box[0] or x > bounding_box[2] or
        y < bounding_box[1] or y > bounding_box[3]
    ):
        return None, None

    # bounding box exists and the center is within the box
    return x, y


@timeit
def findInOrder(
    image: MatLike, templates: list[Template], names: list[str],
    similarity_threshold: float = DEFAULT_TRHESHOLD, bounding_box=None
):
    """
    return the first match's center, if not found, return None, None
    templates: list of template images
    names: list of template names
    screen_gray: screenshot in gray scale
    similarity_threshold: threshold for matching
    bounding_box: boundary box for searching
    """
    for template, name in zip(templates, names):
        name = name.split("\\")[-1]
        x, y = find_image_center(image, template, similarity_threshold)
        if x is None:
            continue
        if bounding_box is None or bounding_box[0] <= x <= bounding_box[2] and bounding_box[1] <= y <= bounding_box[3]:
            print(f"found {name} at ({x}, {y})")
            return x, y
    print("not found")
    return None, None


def adb_click(x, y, device: AdbDevice | None = None):
    """
    click on the screen at (x, y) using adb
    """
    if device is None:
        device = get_adb_device()
    device.shell(f"input tap {x} {y}")
