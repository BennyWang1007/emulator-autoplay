"""Talking to an Android device or emulator through adb."""
import subprocess
import time

import cv2
import numpy as np
from cv2.typing import MatLike
from ppadb.client import Client as AdbClient
from ppadb.device import Device as AdbDevice

from autoplay.core.logger import Logger

# Without this, every adb command opens a black window for a moment when the program has no console itself
NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def list_adb_devices() -> list[AdbDevice]:
    """Connected devices, starting the adb server first if it is not running."""
    try:
        return AdbClient(host='127.0.0.1', port=5037).devices()
    except RuntimeError:
        Logger("autoplay").warning('ADB server not running, retrying...')
        subprocess.run('adb devices', shell=True, creationflags=NO_WINDOW)
        time.sleep(2)
        return AdbClient(host='127.0.0.1', port=5037).devices()


def choose_adb_device() -> AdbDevice:
    """The connected device; asks which one when there are several."""
    devices = list_adb_devices()
    if not devices:
        raise RuntimeError('No devices found')

    if len(devices) == 1:
        Logger("autoplay").info(f"Device found: {devices[0].serial}")
        return devices[0]

    print("Multiple devices found, please select one")
    for i, device in enumerate(devices):
        print(f"{i}: {device.serial}")
    return devices[int(input("Enter the index of the device: "))]


class DeviceShell:
    """Runs commands on one device."""

    def __init__(self, serial: str, logger: Logger) -> None:
        self.serial = serial
        self.logger = logger

    def run(self, command: str, retries: int = 3, interval: float = 1.0) -> str:
        """
        Send ADB command to the device and return the output.
        Args:
            command (str): The ADB command to send.
            retries (int): Number of times to retry if the command fails.
            interval (float): Time in seconds to wait between retries.
        Returns:
            str: The output of the ADB command.
        """
        full_cmd = f"adb -s {self.serial} shell \"{command}\""

        for attempt in range(1, retries + 1):
            try:
                # use subprocess.run to execute the command and capture output
                result = subprocess.run(
                    full_cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    check=True,
                    creationflags=NO_WINDOW,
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

    def screencap(self) -> MatLike:
        process = subprocess.run(
            ["adb", "-s", self.serial, "exec-out", "screencap", "-p"],
            stdout=subprocess.PIPE, creationflags=NO_WINDOW
        )
        image = cv2.imdecode(np.frombuffer(process.stdout, np.uint8), cv2.IMREAD_COLOR) if process.stdout else None
        if image is None:
            raise RuntimeError("Failed to decode image from screencap")
        return image

    def physical_size(self) -> tuple[int, int] | None:
        """(width, height) as reported by the device, whatever its orientation."""
        output = self.run("wm size")
        if "Physical size:" not in output:
            return None
        width, height = map(int, output.split("Physical size:")[1].split()[0].split("x"))
        return width, height

    def is_portrait(self) -> bool:
        output = self.run("dumpsys input | grep SurfaceOrientation", retries=2, interval=0.5)
        # Usually 0 or 2 is portrait and 1 or 3 landscape, but LdPlayer is the other way around
        try:
            orientations = [int(line.split(":")[-1]) for line in output.splitlines() if "SurfaceOrientation" in line]
        except ValueError:
            orientations = []
        if orientations:
            return any(orientation in (1, 3) for orientation in orientations)

        self.logger.warning("Could not parse SurfaceOrientation precisely, falling back to aspect ratio.")
        size = self.physical_size()
        return size is None or size[0] <= size[1]
