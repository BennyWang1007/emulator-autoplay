# import os
import sys
import time

from script_kit import ScriptTool, DEBUG_LEVEL_INFO  # , Box

# sys.path.append('tos_auto_play')
from utils import Logger
from tos_templates import load_templates


# TOS_DIR = os.path.join(os.path.dirname(__file__), "autoplay/games/tos/assets/")
# TOS_SAMSUNG_DIR = os.path.join(os.path.dirname(__file__), "tos_material/for_samsung/")


"""
This script is going to:
1. Click Emilia icon to use its skill, then click terry icon to use its skill
2. Click empty coleader slot and choose coleader terry
3. Enter the battle
4. Collect drop items
5. Play the same battle again
6. If no enough stamina, recover stamina by using max stamina potion
"""


def main(max_play_times: int | None = None) -> None:

    """ ------------------ Initialize ------------------ """

    scale_factor = 0.5

    script_tool = ScriptTool(scale_factor=scale_factor)
    script_tool.random_offset = False
    script_tool.set_debug_level(DEBUG_LEVEL_INFO)

    # script_tool.loose_area_search = True

    logger = Logger(__name__)

    logger.info("Start loading templates")

    templates = load_templates(script_tool)

    # item_lists = [
    #     templates["bronze_card"],
    #     templates["silver_card"],
    #     templates["platinum_card"]
    # ]

    """ ------------------ Main Loop ------------------ """
    logger.info("Start auto play")

    found_potion = False

    # max_play_times = 100
    if max_play_times is None:
        max_play_times = 100
    cur_play_times = 1

    max_potion_usage = 20
    cur_potion_usage = 0

    has_clicked_emilia = False
    has_clicked_emilia_opt2 = False

    while cur_play_times <= max_play_times:

        if script_tool.quit:
            break

        if script_tool.paused:
            time.sleep(0.1)
            continue

        script_tool.screencap()  # at average 2.1 seconds for Samsung phone

        if not has_clicked_emilia:
            if script_tool.find_template_and_click(templates["emilia_skill"]):
                continue

            if not has_clicked_emilia_opt2:
                if script_tool.find_template_and_click(templates["emilia_skill_opt2"]):
                    has_clicked_emilia_opt2 = True
                    continue
            else:
                if script_tool.find_template_and_click(templates["active_skill_confirm"]):
                    has_clicked_emilia = True
                    continue

        else:
            if script_tool.find_template_and_click([templates["terry_skill"]]):
                continue

        if script_tool.find_template_from_screen(templates["is_empty_coleader"]):
            # script_tool.click_unscaled(964, 640)  # position of empty coleader slot (SAMSUNG)
            script_tool.click_unscaled(800, 480)  # position of empty coleader slot
            logger.info("found empty coleader")
            time.sleep(0.5)
            continue

        if script_tool.find_template_and_click([templates["coleader_terry"], templates["confirm_coleader"]]):
            continue

        if script_tool.find_template_and_click(templates["confirm_to_battle"], time_sleep=5):
            has_clicked_emilia = False
            has_clicked_emilia_opt2 = False
            logger.info(f"Start battle, progress: {cur_play_times}/{max_play_times}")
            continue

        # if script_tool.find_template_and_click(item_lists, time_sleep=5):
        #     logger.info(f"Finish, progress: {cur_play_times}/{max_play_times}")
        #     continue

        if found_potion:
            if script_tool.find_template_and_click(templates["confirm_use_potion"]):
                found_potion = False
                continue

        if script_tool.find_template_and_click(
            [templates["stamina_potion_max"], templates["stamina_potion_100"], templates["stamina_potion_50"]],
            time_sleep=2
        ):
            if cur_potion_usage >= max_potion_usage:
                logger.warning("Max potion usage reached, stop the script")
                sys.exit(0)

            cur_potion_usage += 1
            logger.info(f"Use stamina potion, progress: {cur_potion_usage}/{max_potion_usage}")
            found_potion = True
            continue

        if script_tool.find_template_and_click(
            [templates["stamina_recovered"], templates["level_up"]]
        ):
            continue

        if script_tool.find_template_and_click(templates["play_again"]):
            cur_play_times += 1
            # logger.info(f"Finish, progress: {cur_play_times}/{max_play_times}")
            continue

        time.sleep(1)


if __name__ == "__main__":
    # the first argument is the max play times
    if len(sys.argv) > 1:
        main(int(sys.argv[1]))
    else:
        main()
