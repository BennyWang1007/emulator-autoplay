import os
import sys
import time

import cv2
import numpy as np
import pyautogui as pg

import script_kit as sk
from autoplay.config import config
from autoplay.core.templates import load_templates
from script_kit import DEVICE_RESOLUTION
from candy_crush_grid import (
    read_screen_and_find_candies,
    gridify_candies,
    find_possible_moves,
)

# ------------------ Constants ------------------
SCALE_FACTOR = 0.5

# ------------------ Templates Names ------------------
DIR = os.path.dirname(__file__)
MATERIAL_DIR = os.path.join(DIR, "candy_crush_material")


def getBoundary() -> None | list:
    """ Return the boundary box of the game screen if found, otherwise None """
    image = cv2.imread(os.path.join(MATERIAL_DIR, "boundary.png"))
    image2 = cv2.imread(os.path.join(MATERIAL_DIR, "boundary2.png"))

    assert image is not None, "boundary.png not found"
    assert image2 is not None, "boundary2.png not found"

    x, y = sk.find_image_center_from_screen(image)
    x2, y2 = sk.find_image_center_from_screen(image2)

    if x is None or y is None or x2 is None or y2 is None:
        return None
    else:
        x -= image.shape[1] // 2
        y += image.shape[0] // 2
        x2 -= image2.shape[1] // 2
        y2 += image2.shape[0] // 2
        return [x, y, x2, y2]


def screen_pos_to_adb_click(x: float, y: float, boundary_box):
    if boundary_box is None:
        print("boundary is None")
        return
    screen_x = (x - boundary_box[0]) / (boundary_box[2] - boundary_box[0]) * DEVICE_RESOLUTION[0]
    screen_y = (y - boundary_box[1]) / (boundary_box[3] - boundary_box[1]) * DEVICE_RESOLUTION[1]
    sk.adb_click(int(screen_x), int(screen_y))


def random_eliminate_once(script_tool: sk.ScriptTool, threshold: float = 0.7) -> bool:
    """
    Perform a random elimination move by:
    1. Detecting candies
    2. Finding possible moves
    3. Swiping to perform the first valid move

    Returns True if a move was performed, False otherwise.
    """

    screen = script_tool.original_screen

    found_candies = read_screen_and_find_candies(screen, use_mask=False, threshold=threshold)
    if len(found_candies) < 3:
        return False

    grid_dict, grid_size, _, grid_positions = gridify_candies(found_candies)

    moves = find_possible_moves(grid_dict, grid_size)

    if len(moves) == 0:
        # return False
        # Try with mask enabled
        found_candies = read_screen_and_find_candies(screen, use_mask=True, threshold=threshold)
        if len(found_candies) < 3:
            return False

        grid_dict, grid_size, _, grid_positions = gridify_candies(found_candies)
        moves = find_possible_moves(grid_dict, grid_size)
        if len(moves) == 0:
            return False

    # Get screen positions for the first move
    pos1, pos2 = moves[0]
    screen_pos1 = grid_positions.get(pos1)
    screen_pos2 = grid_positions.get(pos2)

    if screen_pos1 and screen_pos2:
        script_tool.swipe(screen_pos1[0], screen_pos1[1], screen_pos2[0], screen_pos2[1], duration=0.2)
        return True

    return False


def main(**kwargs):

    """
    kwargs: mode: adb or pyautogui
    when mode is adb, use adb screenshot and click
    when mode is pyautogui, use pyautogui screenshot and click by adb
    """
    templates = load_templates(MATERIAL_DIR, SCALE_FACTOR)
    templates_ingame = templates["launch_btn"] + templates["bomb"]
    templates_click = [
        template
        for group in ("letsgo_btn", "next_btn", "ok_btn", "start_btn", "continue_btn", "play_btn",
                      "claim_btn", "sweet_btn", "close_btn", "skip", "egg")
        for template in templates[group]
    ]
    click_names = [template.name for template in templates_click]
    templates_cross = templates["cross"]
    templates_rare = templates["rare"]
    templates_launch = templates["launch_btn"]

    # print(kwargs)
    mode = kwargs.get("mode", "adb")
    boundary_box = None
    script_tool = sk.ScriptTool(mode=mode, scale_factor=0.5)
    script_tool.set_debug_level(sk.DEBUG_LEVEL_INFO)
    script_tool.set_debug_level(sk.DEBUG_LEVEL_DEBUG)

    current_file = os.path.basename(__file__)
    log_filename = f"{os.path.splitext(current_file)[0]}_{mode}.log"
    script_tool.set_template_logging(True, log_filename)

    modeAdbHandler = ModeAdbHandler()

    if mode == "pyautogui":
        # print("using pyautogui mode")
        script_tool.logger.info("using pyautogui mode")
        boundary_box = getBoundary()

        if boundary_box is None:
            # print("boundary not found")
            script_tool.logger.warning("boundary not found")
            return
        # print(f'{boundary_box=}', flush=True)
        script_tool.logger.info(f'{boundary_box=}')
    else:
        mode = "adb"
        # print("using adb mode")
        script_tool.logger.info("using adb mode")

    resize_multiplier = 1 / SCALE_FACTOR
    # if resize_multiplier != 1:
    #     def resize_templates(templates: list[MatLike]) -> list[MatLike]:
    #         return [
    #             cv2.resize(
    #                 template,
    #                 (int(template.shape[1] / resize_multiplier), int(template.shape[0] / resize_multiplier)),
    #                 interpolation=cv2.INTER_LINEAR) for template in templates
    #         ]
    #     templates_click = resize_templates(templates_click)
    #     templates_cross = resize_templates(templates_cross)
    #     templates_rare = resize_templates(templates_rare)

    threshold = 0.85
    # start_t = time.time()
    paused = False
    last_found_time = time.time()

    in_playing_stage = False
    eliminate_count = 0
    eliminate_fail_count = 0
    eliminate_failed_once = False

    while True:

        if script_tool.quit:
            break

        if script_tool.paused:
            paused = True
            time.sleep(0.1)
            continue

        if paused:
            paused = False
            last_found_time = time.time()

        if in_playing_stage:
            script_tool.screencap()

            if script_tool.find_template_and_click(templates_launch):
                script_tool.logger.info("found launch button, click and continue playing")
                time.sleep(3)
                continue

            if random_eliminate_once(script_tool, threshold=0.8):
                eliminate_count += 1
                time.sleep(3)
            else:
                eliminate_fail_count += 1
                if eliminate_fail_count >= 3:
                    in_playing_stage = False
                    eliminate_count = 0
                    eliminate_fail_count = 0
                    # script_tool.logger.warning("failed to perform 6 random eliminations, exit playing stage")
                    # script_tool.pause()
                    # paused = True
                    # eliminate_failed_once = True
                time.sleep(0.5)

            if eliminate_count >= 6:
                in_playing_stage = False
                eliminate_count = 0
                eliminate_fail_count = 0
                script_tool.logger.info("successfully performed 6 random eliminations, exit playing stage")
                # Set timer to re-enter playing stage in 20 seconds instead of 30
                last_found_time = time.time() - 10
            continue

        if mode == "pyautogui":
            screen = pg.screenshot()
            screen_gray = cv2.cvtColor(np.array(screen), cv2.COLOR_RGB2GRAY)
            if resize_multiplier != 1:
                new_shape = (int(screen_gray.shape[1] * resize_multiplier),
                             int(screen_gray.shape[0] * resize_multiplier))
                screen_gray = cv2.resize(screen_gray, new_shape, interpolation=cv2.INTER_LINEAR)

            x, y = sk.findInOrder(screen_gray, templates_click, click_names, threshold, boundary_box)

            if x is None or y is None:
                # any out-game template is found, reset last_found_time
                last_found_time = time.time()
            else:
                if resize_multiplier != 1:
                    x *= resize_multiplier
                    y *= resize_multiplier
                screen_pos_to_adb_click(x, y, boundary_box)

        elif mode == "adb":
            # any out-game template is found, reset last_found_time
            found = modeAdbHandler.modeAdb(
                script_tool,
                templates_ingame,
                templates_click,
                templates_cross,
                templates_rare
            )
            if found:
                eliminate_failed_once = False
                last_found_time = time.time()

        # if int(time.time() - last_found_time) % 10 == 0:
        #     script_tool.logger.info(f'last found {time.time() - last_found_time} seconds ago')

        if time.time() - last_found_time > 30:
            if eliminate_failed_once:
                script_tool.logger.warning("continuous not found out-game templates for 30 seconds, but failed to perform random elimination once, so keep waiting")
                paused = True
                script_tool.pause()
                eliminate_failed_once = False
                continue
            script_tool.logger.warning("continuous not found out-game templates for 40 seconds, entering playing stage")
            eliminate_count = 0
            eliminate_fail_count = 0
            in_playing_stage = True

        time.sleep(0.2)


class ModeAdbHandler:
    def __init__(self):
        self.not_found_count = 0
        self.still_not_found_count = 0

    def modeAdb(
        self,
        script_tool: sk.ScriptTool,
        templates_ingame,
        templates_click,
        templates_cross,
        templates_rare
    ) -> bool:
        """
        return True if any out-game template is found
        """
        script_tool.screencap()

        # if script_tool.find_template_and_click(templates_ingame):
        if script_tool.find_template_and_click(templates_ingame) or script_tool.find_template_and_click(templates_rare):
            self.not_found_count = 0
            return False

        if script_tool.find_template_and_click(templates_click):
            self.not_found_count = 0
            return True

        if self.not_found_count > 4:
            if (
                script_tool.find_template_and_click(templates_cross)
                or script_tool.find_template_and_click(templates_rare)
            ):
                self.not_found_count = 0
                return True

        self.not_found_count += 1

        if self.not_found_count > 0:
            # save screenshot to E:/screenshot_%Y%m%d_%H%M%S.png
            screenshot = script_tool.original_screen
            screenshot_path = str(config.screenshot_dir / f"screenshot_{time.strftime('%Y-%m-%d_%H-%M-%S')}.png")
            script_tool.logger.warning(f"save screenshot to {screenshot_path}")
            cv2.imwrite(screenshot_path, screenshot)

        if self.not_found_count > 24:
            script_tool.logger.error("not found for 24 times, pause")
            script_tool.pause()

        return False


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(mode=sys.argv[1])
    else:
        main()
