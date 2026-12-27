import os
import sys
import time

from script_kit import ScriptTool, DEBUG_LEVEL_INFO, DEBUG_LEVEL_DEBUG

from utils import Logger
# from script_kit import Template
from autoplay.core.window import TopMostWindow

from tos_toolkit import CardScreenAnalyzer
from tos_templates import load_templates


TOS_DIR = os.path.join(os.path.dirname(__file__), "autoplay/games/tos/assets/")


def alert_user() -> None:
    """Alert the user by making the simulator window topmost."""
    # make the window "雷電模擬器" topmost
    topmost_window = TopMostWindow("雷電模擬器")
    # topmost_window.set_topmost()
    topmost_window.bring_to_front()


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
    # script_tool.set_debug_level(DEBUG_LEVEL_DEBUG)

    analyzer = CardScreenAnalyzer(screen_size=(900, 1600))
    analyzer.load_all_card_safezone_templates()

    # script_tool.loose_area_search = True

    logger = Logger(__name__)

    logger.info("Start loading templates")

    templates = load_templates(script_tool)

    empty_coleader_templates = [
        templates["is_empty_coleader"],
        templates["is_empty_coleader1"],
        templates["is_empty_coleader2"],
        templates["is_empty_coleader3"],
        templates["is_empty_coleader_new"],
    ]

    level_name_templates = [
        templates["joint_operation_level_name_inner"],
        templates["joint_operation_level_name_outer"],
    ]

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

    while cur_play_times <= max_play_times:

        if script_tool.quit:
            break

        if script_tool.paused:
            time.sleep(0.1)
            continue

        script_tool.screencap()  # at average 2.1 seconds for Samsung phone
        analyzer.set_screen(script_tool.original_screen)

        # in_battle, _ = analyzer.test_position_and_avail(0, analyzer.name_to_id("帝釋天"))
        in_battle = script_tool.find_template_from_screen([templates["health_bar_icon"]])

        if in_battle:
            route = analyzer.gen_simple_route(start_grid=(0, 0), end_grid=(0, 1))  # move to the leader icon
            script_tool.move_route(route, max_offset=5)
            time.sleep(0.5)
            continue

        if script_tool.find_template_and_click(level_name_templates):
            print("found level_name")
            time.sleep(0.5)
            continue

        if script_tool.find_template_from_screen(empty_coleader_templates):
            # script_tool.click_unscaled(964, 640)  # position of empty coleader slot (SAMSUNG)
            # script_tool.click_unscaled(800, 480)  # position of empty coleader slot
            script_tool.click_found()
            logger.info("found empty coleader")
            time.sleep(0.5)
            continue

        # if script_tool.find_template_and_click([templates["coleader_terry"], templates["confirm_coleader"]]):
        found_coleader, coord = analyzer.test_choose_coleader("阿賴耶識")
        if found_coleader:
            print(f"found_coleader: {found_coleader}, coord: {coord}")
            script_tool.click_unscaled(coord[0], coord[1])
            time.sleep(0.5)
            continue

        if script_tool.find_template_and_click([templates["confirm_coleader"]]):
            print("found confirm_coleader")
            time.sleep(1)
            continue

        if script_tool.find_template_and_click(
            [templates["confirm_to_battle"], templates["confirm_to_battle_high"]],
            time_sleep=10
        ):
            print("found confirm_to_battle")
            # reset flags for next battle
            cur_play_times += 1
            logger.info(f"Start battle, progress: {cur_play_times}/{max_play_times}")
            continue

        # if script_tool.find_template_and_click(item_lists, time_sleep=5):
        #     logger.info(f"Finish, progress: {cur_play_times}/{max_play_times}")
        #     continue

        if found_potion:
            if script_tool.find_template_and_click(templates["confirm_use_potion"]):
                print("found confirm_use_potion")
                found_potion = False
                continue

        if script_tool.find_template_and_click(templates["spirit_potion"], time_sleep=2):
            print("found spirit_potion")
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
            print("found stamina_recovered or level_up")
            continue

        if script_tool.find_template_and_click(templates["play_again"]):
            print("found play_again")
            # cur_play_times += 1
            # logger.info(f"Finish, progress: {cur_play_times}/{max_play_times}")
            continue

        if script_tool.find_template_and_click(templates["back_to_menu"]):
            print("found back_to_menu")
            continue

        time.sleep(1)


if __name__ == "__main__":
    # the first argument is the max play times
    if len(sys.argv) > 1:
        main(int(sys.argv[1]))
    else:
        main()
