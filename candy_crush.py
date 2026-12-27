import os
import sys
import time

import cv2
from cv2.typing import MatLike
import numpy as np
import pyautogui as pg

import script_kit as sk
from autoplay.config import config
from script_kit import DEVICE_RESOLUTION, Template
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


def load_prefix(prefix: str, dir: str = MATERIAL_DIR) -> list[str]:
    """
    Load all files with the given prefix from the MATERIAL_DIR.
    """
    return [f for f in os.listdir(dir) if f.startswith(prefix) and f.endswith('.png')]


# LAUNCH_BTN = ["launch_btn.png", "launch_btn2.png"]
# BOMB = ["bomb.png", "bomb2.png"]
# NEXT_BTN = ["next_btn.png", "next_btn2.png"]
# CROSS = ["cross.png", "cross2.png", "cross3.png", "cross_seasonpass.png"]
# CONTINUE_BTN = ["continue_btn.png", "continue_btn2.png", "continue_btn3.png", "continue_btn4.png"]
# PLAY_BTN = [f"play_btn{i}.png" if i > 1 else "play_btn.png" for i in range(1, 9)]
# CLAIM_BTN = [f"claim_btn{i}.png" if i > 1 else "claim_btn.png" for i in range(1, 9)]
# CLOSE_BTN = ["close_btn.png", "close_btn2.png"]
# SKIP = ["skip.png"]
# LETSGO_BTN = ["letsgo_btn.png"]
# SWEET_BTN = ["sweet_btn.png", "sweet_btn2.png", "sweet_btn3.png", "sweet_btn4.png", "sweet_btn5.png",
#              "sweet_btn6.png", "sweet_btn7.png"]

# OK_BTN = ["ok_btn.png"]

# # rare case
# RARES = [
#     "rare_start_race.png",
#     "rare_tap_to_continue.png",
#     "rare_tap_to_continue2.png",
#     "rare_claim.png",
#     "rare_close.png",
#     "rare_sweet.png", "rare_sweet2.png",
#     "rare_gotomap.png",
#     "rare_letsgo.png",
#     "rare_start.png",
#     "rare_start2.png",
#     "rare_start3.png",
#     "rare_start4.png",
#     "rare_tap_to_skip.png",
#     "rare_play_btn.png",
# ]

# EGG = ["egg.png", "egg2.png", "egg3.png"]


LAUNCH_BTN = load_prefix("launch_btn")
BOMB = load_prefix("bomb")
NEXT_BTN = load_prefix("next_btn")
CROSS = load_prefix("cross")
CONTINUE_BTN = load_prefix("continue_btn")
PLAY_BTN = load_prefix("play_btn")
CLAIM_BTN = load_prefix("claim_btn")
CLOSE_BTN = load_prefix("close_btn")
SKIP = load_prefix("skip")
LETSGO_BTN = load_prefix("letsgo_btn")
SWEET_BTN = load_prefix("sweet_btn")
START_BTN = load_prefix("start_btn")
OK_BTN = load_prefix("ok_btn")

# rare case
RARES = load_prefix("rare_")
EGG = load_prefix("egg")


# These are templates from other resolution
DO_RESCALE = ["bomb.png", "bomb2.png", "play_btn.png", "play_btn2.png",
              "continue_btn.png", "continue_btn2.png", "continue_btn3.png", "claim_btn4.png", "claim_btn5.png",
              "letsgo_btn.png", "sweet_btn.png", "sweet_btn2.png", "sweet_btn3.png", "sweet_btn4.png", "ok_btn.png",
              "close_btn.png", "close_btn2.png", "cross.png", "cross2.png", "cross3.png", "cross_seasonpass.png",
              "rare_claim.png", "rare_sweet.png", "rare_sweet2.png", "rare_letsgo.png",
              "rare_start.png", "rare_start2.png"]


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


def read_image(filename: str) -> MatLike:
    """ Return a resized image """
    filepath = os.path.join(MATERIAL_DIR, filename)
    image = cv2.imread(filepath)
    assert image is not None, f"{filepath} not found"
    # resize from (546, 984) to (900, 1600)
    # if os.path.basename(file_path) not in DONT_RESCALE:
    if os.path.basename(filepath) in DO_RESCALE:
        new_shape = (int(image.shape[1] * 900 // 546), int(image.shape[0] * 1600 // 984))
        image = cv2.resize(image, new_shape, interpolation=cv2.INTER_LINEAR)
        # print(f'{os.path.basename(filepath)}, ', end='')
    return image


def read_template(filename: str) -> Template:
    image = read_image(filename)
    assert image is not None, f"{filename} not found"
    filename_no_ext = os.path.splitext(filename)[0]
    return Template(image, name=filename_no_ext, scale_factor=SCALE_FACTOR)


def validate_file(*file_groups: list[str]) -> bool:
    for file_group in file_groups:
        for file_path in file_group:
            # if not os.path.isfile(file_path):
            if not os.path.isfile(os.path.join(MATERIAL_DIR, file_path)):
                print(f'{file_path} not found')
                return False
    return True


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
    ingame_names = LAUNCH_BTN + BOMB
    click_names = LETSGO_BTN + NEXT_BTN + OK_BTN + START_BTN + CONTINUE_BTN + PLAY_BTN + CLAIM_BTN + SWEET_BTN + CLOSE_BTN + SKIP + EGG
    cross_names = CROSS
    rare_names = RARES

    # check if file exist
    if not validate_file(ingame_names, click_names, cross_names, rare_names):
        return

    templates_ingame = [read_template(file_path) for file_path in ingame_names]
    templates_click = [read_template(file_path) for file_path in click_names]
    templates_cross = [read_template(file_path) for file_path in cross_names]
    templates_rare = [read_template(file_path) for file_path in rare_names]
    templates_launch = [read_template(file_path) for file_path in LAUNCH_BTN]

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
