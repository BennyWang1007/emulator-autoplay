import os
import sys
import time

from script_kit import ScriptTool, Box, MatLike

from utils import Logger
from tos_templates import load_templates



"""
This script is going to:
1. Click terry icon to use its skill
2. Click empty coleader slot and choose coleader terry
3. Enter the battle
4. Collect drop items
5. Play the same battle again
6. If no enough stamina, recover stamina by using full stamina potion
"""


def main(max_play_times: int | None = None) -> None:

    """ ------------------ Initialize ------------------ """

    scale_factor = 0.5

    script_tool = ScriptTool(scale_factor=scale_factor)
    script_tool.random_offset = False

    # script_tool.loose_area_search = True

    # adb_controller = AdbEventController(script_tool.device)
    # read_templates()

    logger = Logger(__name__)

    logger.info("Start loading templates")

    templates = load_templates(script_tool)

    item_lists = [
        templates["bronze_card"],
        templates["silver_card"],
        templates["platinum_card"]
    ]

    """ ------------------ Main Loop ------------------ """
    logger.info("Start auto play")

    found_potion = False

    # max_play_times = 100
    if max_play_times is None:
        max_play_times = 100
    cur_play_times = 1

    max_potion_usage = 20
    cur_potion_usage = 0

    while cur_play_times <= max_play_times:

        if script_tool.quit:
            break

        if script_tool.paused:
            time.sleep(0.1)
            continue

        script_tool.screencap()  # at average 2.1 seconds for Samsung phone

        # if script_tool.find_template_and_click([templates["terry"], templates["魔滅"]]):
        #     continue

        if script_tool.find_template_from_screen(templates["is_empty_coleader"]):
            script_tool.click_unscaled(964, 640)  # position of empty coleader slot
            logger.debug("found empty coleader")
            time.sleep(0.5)
            continue

        # if script_tool.find_template_and_click([templates["coleader_terry"], templates["confirm_coleader"]]):
        if script_tool.find_template_and_click([templates["coleader_moriarty"], templates["confirm_coleader"]]):
            continue

        if script_tool.find_template_and_click(templates["confirm_to_battle"], time_sleep=5):
            logger.info(f"Start battle, progress: {cur_play_times}/{max_play_times}")
            cur_play_times += 1
            continue

        # if script_tool.find_template_and_click(item_lists, time_sleep=5):
        if script_tool.find_template_from_screen(item_lists):
            script_tool.click_unscaled(500, 2200)
            time.sleep(5)
            logger.info(f"Finish, progress: {cur_play_times}/{max_play_times}")
            continue

        if found_potion:
            if script_tool.find_template_and_click(templates["confirm_use_potion"]):
                found_potion = False
                continue

        if script_tool.find_template_and_click(templates["use_max_potion"], time_sleep=2):
            if cur_potion_usage >= max_potion_usage:
                # print("No enough stamina potion")
                logger.warning("No enough stamina potion")
                sys.exit(0)

            cur_potion_usage += 1
            # print(f"Use stamina potion, progress: {cur_potion_usage}/{max_potion_usage}")
            logger.info(f"Use stamina potion, progress: {cur_potion_usage}/{max_potion_usage}")
            found_potion = True
            continue

        if script_tool.find_template_and_click(
            [templates["play_again"], templates["stamina_recovered"],
             templates["level_up"], templates["confirm_card_clicked"], templates["skill_lv_up"]],
        ):
            continue

        # rune, sim = test_rune_at(script_tool.original_screen, 0, 0)
        # # rune, sim = 0, 0
        # # make screen crupped from (0, 1275) to (1080, 2175)
        # # rune, sim = test_rune_at(script_tool.original_screen[1275:2175, :], 0, 0)
        # if sim > 0.9:
        #     # script_tool.swipe(0, 0, 0, 0, duration=0.5)
        #     adb_controller.route_move([(0, 0), (0, 1)])
        # print(f"rune: {rune}, sim: {sim}")

        if script_tool.find_template_from_screen(templates["terry_activated"]):
            script_tool.swipe(90, 1185, 90, 1365)
            time.sleep(2)
            continue

        time.sleep(1)


if __name__ == "__main__":
    # let the first argunment be the max play times
    if len(sys.argv) > 1:
        main(int(sys.argv[1]))
    else:
        main()
