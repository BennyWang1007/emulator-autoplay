# import os
import sys
import time

# sys.path.append('tos_auto_play')

from script_kit import ScriptTool, DEBUG_LEVEL_INFO
from tos_templates import load_templates
from tos_toolkit import CardScreenAnalyzer
from utils import Logger


# TOS_DIR = os.path.join(os.path.dirname(__file__), "tos_material/")
# TOS_SAMSUNG_DIR = os.path.join(os.path.dirname(__file__), "tos_material/for_samsung/")


"""
This script is going to:
1. Click Terry icon to use his skill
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

    analyzer = CardScreenAnalyzer(screen_size=(900, 1600))
    analyzer.load_all_card_safezone_templates()

    templates = load_templates(script_tool)

    # item_lists = [
    #     templates["bronze_card"],
    #     templates["silver_card"],
    #     templates["platinum_card"]
    # ]

    """ ------------------ Main Loop ------------------ """
    logger.info("Start auto play")

    found_potion = False

    max_play_times = 140
    if max_play_times is None:
        max_play_times = 100
    cur_play_times = 1

    max_potion_usage = 20
    cur_potion_usage = 0

    SKILL_STATE = 0

    # while cur_play_times <= max_play_times:
    while True:

        if script_tool.quit:
            break

        if script_tool.paused:
            time.sleep(0.1)
            continue

        script_tool.screencap()  # at average 2.1 seconds for Samsung phone
        analyzer.set_screen(script_tool.original_screen)

        match SKILL_STATE:
            case 0:
                is_george, avail_george = analyzer.test_position_and_avail(
                    pos_index=2, card_id=analyzer.name_to_id("祈愛的聖女・艾莉亞")
                )
                if is_george and avail_george:
                    pos = analyzer.grid_to_coords((2, -1))
                    script_tool.click_unscaled(pos[0], pos[1])
                    time.sleep(1)
                    SKILL_STATE = 1
                    continue
            case 1:
                is_light_roid, avail_light_roid = analyzer.test_position_and_avail(
                    pos_index=1, card_id=analyzer.name_to_id("三重詠唱‧ 洛伊德")
                )
                if is_light_roid and avail_light_roid:
                    pos = analyzer.grid_to_coords((1, -1))
                    script_tool.click_unscaled(pos[0], pos[1])
                    time.sleep(2)
                    SKILL_STATE = 2
                    continue
            case 2:
                is_terry, terry_avail = analyzer.test_position_and_avail(
                    pos_index=0, card_id=analyzer.name_to_id("terry")
                )
                if is_terry and terry_avail:
                    pos = analyzer.grid_to_coords((0, -1))
                    script_tool.click_unscaled(pos[0], pos[1])
                    time.sleep(1)
                    SKILL_STATE = 3
                    continue

        # if script_tool.find_template_and_click([templates["terry_skill"]]):
        #     continue

        if script_tool.find_template_from_screen(templates["is_empty_coleader"]):
            # script_tool.click_unscaled(964, 640)  # position of empty coleader slot (SAMSUNG)
            script_tool.click_unscaled(800, 480)  # position of empty coleader slot
            logger.info("found empty coleader")
            time.sleep(0.5)
            continue

        if script_tool.find_template_and_click([templates["coleader_terry"], templates["confirm_coleader"]]):
            continue

        if script_tool.find_template_and_click(templates["confirm_to_battle"], time_sleep=5):
            logger.info(f"Start battle, progress: {cur_play_times}/{max_play_times}")
            SKILL_STATE = 0
            continue

        # if script_tool.find_template_and_click(item_lists, time_sleep=5):
        #     logger.info(f"Finish, progress: {cur_play_times}/{max_play_times}")
        #     continue

        if found_potion:
            if script_tool.find_template_and_click(templates["confirm_use_potion"]):
                found_potion = False
                continue

        if script_tool.find_template_from_screen(
            [templates["stamina_potion_max"], templates["stamina_potion_100"], templates["stamina_potion_50"]],
        ):
            if cur_potion_usage >= max_potion_usage:
                logger.warning("Max potion usage reached, stop the script")
                break

            script_tool.click_found()
            time.sleep(2.0)

            cur_potion_usage += 1
            logger.info(f"Use stamina potion, progress: {cur_potion_usage}/{max_potion_usage}")
            found_potion = True
            continue

        if script_tool.find_template_and_click(
            [templates["stamina_recovered"], templates["level_up"], templates["first_level_clear"]]
        ):
            continue

        if script_tool.find_template_from_screen(templates["play_again"]):
            cur_play_times += 1
            if cur_play_times > max_play_times:
                logger.info("Reached max play times, stop the script")
                break
            script_tool.click_found()
            time.sleep(1.0)
            continue

        time.sleep(1)


if __name__ == "__main__":
    # the first argument is the max play times
    if len(sys.argv) > 1:
        main(int(sys.argv[1]))
    else:
        main()
