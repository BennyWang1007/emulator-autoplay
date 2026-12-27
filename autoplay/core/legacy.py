"""Functions from before ScriptTool, matching on the PC screen. Only Candy Crush's pyautogui mode uses them."""
import subprocess
import time

import cv2
import numpy as np
import pyautogui as pg
from cv2.typing import MatLike
from ppadb.client import Client as AdbClient
from ppadb.device import Device as AdbDevice

from autoplay.core.script_tool import timeit
from autoplay.core.templates import Template


DEFAULT_TRHESHOLD = 0.85

DEVICE_RESOLUTION = (900, 1600)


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
