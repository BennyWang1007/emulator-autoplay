import os
import sys
import time

from script_kit import ScriptTool, Box, DEBUG_LEVEL_INFO

# sys.path.append('tos_auto_play')
from utils import Logger
from script_kit import Template
from topmost_window import TopMostWindow
from tos_toolkit import CardScreenAnalyzer


TOS_DIR = os.path.join(os.path.dirname(__file__), "tos_material/")
TOS_SAMSUNG_DIR = os.path.join(os.path.dirname(__file__), "tos_material/for_samsung/")


def load_templates(script_tool: ScriptTool):
    """Load all templates with structured arguments."""
    return {
        "emilia_skill": script_tool.load_template(
            path=os.path.join(TOS_DIR, "emilia_skill_at184,616_size80,80.png"),
            scan_area=Box(0, 616, 900, 80, width_height=True),  # full screen width
            name="emilia_skill"
        ),

        "emilia_skill_opt2": script_tool.load_template(
            path=os.path.join(TOS_DIR, "emilia_skill_opt2_at368,832_size160,96.png"),
            scan_area=Box(368, 832, 160, 96, width_height=True),
            name="emilia_skill_opt2"
        ),

        "active_skill_confirm": script_tool.load_template(
            path=os.path.join(TOS_DIR, "emilia_skill_confirm_at216,1200_size120,56.png"),
            scan_area=Box(216, 1200, 120, 56, width_height=True),
            name="active_skill_confirm"
        ),

        "terry_skill": script_tool.load_template(
            path=os.path.join(TOS_DIR, "terry_icon_at20,588_size120,100.png"),
            scan_area=Box(0, 588, 900, 100, width_height=True),  # full screen width
            name="terry_skill"
        ),
        "is_empty_coleader": script_tool.load_template(
            path=os.path.join(TOS_DIR, "is_empty_coleader_at732,1176_size140,168.png"),
            scan_area=Box(732, 1176, 140, 168, width_height=True),
            name="is_empty_coleader"
        ),
        "coleader_terry": script_tool.load_template(
            path=os.path.join(TOS_DIR, "coleader_terry_at_x56_size60,124.png"),
            scan_area=Box(56, 0, 60, 1600, width_height=True),  # full screen height
            name="coleader_terry"
        ),
        "confirm_coleader": script_tool.load_template(
            path=os.path.join(TOS_DIR, "confirm_coleader_at620,588_size152,44.png"),
            scan_area=Box(620, 588, 152, 44, width_height=True),
            name="confirm_coleader"
        ),
        "confirm_to_battle": script_tool.load_template(
            path=os.path.join(TOS_DIR, "confirm_to_battle_at680,1476_size120,48.png"),
            scan_area=Box(680, 1476, 120, 48, width_height=True),
            name="confirm_to_battle"
        ),
        # it becomes higher if the level has limitation
        "confirm_to_battle_high": script_tool.load_template(
            path=os.path.join(TOS_DIR, "confirm_to_battle_at680,1456_size120,48.png"),
            scan_area=Box(680, 1456, 120, 48, width_height=True),
            name="confirm_to_battle_high"
        ),
        "bronze_card": script_tool.load_template(
            path=os.path.join(TOS_DIR, "bronze_card_icon.png"),
            scan_area=Box(60, 1000, 800, 600, width_height=True),
            name="bronze_card"
        ),
        "silver_card": script_tool.load_template(
            path=os.path.join(TOS_DIR, "silver_card_icon.png"),
            scan_area=Box(60, 1000, 800, 600, width_height=True),
            name="silver_card"
        ),
        "platinum_card": script_tool.load_template(
            path=os.path.join(TOS_DIR, "platinum_card_icon.png"),
            scan_area=Box(60, 1000, 800, 600, width_height=True),
            name="platinum_card"
        ),
        "play_again": script_tool.load_template(
            path=os.path.join(TOS_DIR, "play_again_at680,1400_size120,120.png"),
            scan_area=Box(680, 1400, 120, 120, width_height=True),
            name="play_again"
        ),
        "stamina_potion_max": script_tool.load_template(
            path=os.path.join(TOS_DIR, "stamina_potion_max_at160,792_size80,80.png"),
            scan_area=Box(160, 0, 80, 1600, width_height=True),  # full screen height
            name="stamina_potion_max"
        ),
        "stamina_potion_50": script_tool.load_template(
            path=os.path.join(TOS_DIR, "stamina_potion_50_at160,496_size80,80.png"),
            scan_area=Box(160, 0, 80, 1600, width_height=True),  # full screen height
            name="stamina_potion_50"
        ),
        "stamina_potion_100": script_tool.load_template(
            path=os.path.join(TOS_DIR, "stamina_potion_100_at160,648_size80,80.png"),
            scan_area=Box(160, 0, 80, 1600, width_height=True),  # full screen height
            name="stamina_potion_100"
        ),
        "confirm_use_potion": script_tool.load_template(
            path=os.path.join(TOS_DIR, "confirm_use_potion_at220,1368_size120,40.png"),
            scan_area=None,
            name="confirm_use_potion"
        ),
        "stamina_recovered": script_tool.load_template(
            path=os.path.join(TOS_DIR, "stamina_recovered_at372,680_size188,64.png"),
            scan_area=None,
            name="stamina_recovered"
        ),
        "level_up": script_tool.load_template(
            path=os.path.join(TOS_DIR, "level_up_at380,680_size200,64.png"),
            scan_area=Box(380, 680, 200, 64, width_height=True),
            name="level_up"
        ),
        "chrono_in_moriaty": script_tool.load_template(
            path=os.path.join(TOS_DIR, "chrono_in_moriaty_at56,680_size40,40.png"),
            scan_area=Box(56, 680, 40, 40, width_height=True),
            name="chrono_in_moriaty"
        )
    }


SKILL_START_POS = (0, 1000)
SKILL_SIZE = (100, 100)


def template_to_skill_pos(template: Template, pos: int) -> Template:
    """Limit template to a specific skill position."""
    assert pos in (1, 2, 3, 4, 5, 6), "pos must be in (1, 2, 3, 4, 5, 6)"
    return Template(
        path_or_img=template.template,
        scan_area=Box(
            SKILL_START_POS[0] + (pos - 1) * SKILL_SIZE[0],
            SKILL_START_POS[1] + (pos - 1) * SKILL_SIZE[1],
            SKILL_SIZE[0],
            SKILL_SIZE[1],
            width_height=True
        ),
        name=template.name + f" at_pos{pos}" if template.name else None
    )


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

    analyzer = CardScreenAnalyzer(screen_size=(900, 1600))
    analyzer.load_all_card_safezone_templates()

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

    chrono_ined = False
    chrono_ined = True
    skill_setup = False

    skill_setup_wood_roid1 = False
    skill_setup_wood_roid2 = False
    skill_setup_light_roid = False

    skill_used_1_2 = False
    skill_used_2_2 = False
    skill_used_5_2 = False

    while cur_play_times <= max_play_times:

        if script_tool.quit:
            break

        if script_tool.paused:
            time.sleep(0.1)
            continue

        script_tool.screencap()  # at average 2.1 seconds for Samsung phone
        analyzer.set_screen(script_tool.original_screen)

        in_battle, _ = analyzer.test_position_and_avail(0, analyzer.name_to_id("莫里亞蒂"))

        if in_battle:

            if not chrono_ined:
                analyzer.set_screen(script_tool.original_screen)
                found_chrono, grid = analyzer.test_chrono_icon()
                # if not found_chrono:
                if script_tool.find_template_from_screen(templates["chrono_in_moriaty"]):
                    chrono_ined = True
                    continue
                if not found_chrono:
                    continue
                route = analyzer.gen_simple_route(start_grid=grid, end_grid=(0, -1))  # move to the leader icon
                script_tool.move_route(route, max_offset=5)
                time.sleep(1)

            if not skill_setup:
                if not skill_setup_wood_roid1:
                    _, avail = analyzer.test_position_and_avail(4, analyzer.name_to_id("第七王子‧ 洛伊德"))
                    if avail:
                        pos = analyzer.grid_to_coords((4, -1))
                        script_tool.click_unscaled(pos[0], pos[1])
                        time.sleep(2)
                        script_tool.click_unscaled(440, 580)  # skill opt 1
                        time.sleep(1)
                        script_tool.click_unscaled(280, 1200)  # confirm
                        time.sleep(2)
                        script_tool.click_unscaled(440, 680)  # select heart rune 3 times
                        time.sleep(0.5)
                        script_tool.click_unscaled(440, 680)
                        time.sleep(0.5)
                        script_tool.click_unscaled(440, 680)
                        time.sleep(1)
                        skill_setup_wood_roid1 = True
                        continue
                    else:
                        logger.error("Wood roid 1 not available, please check!")
                        # alert_user()
                        # script_tool.pause()
                        continue

                if not skill_setup_light_roid:
                    _, avail = analyzer.test_position_and_avail(3, analyzer.name_to_id("三重詠唱‧ 洛伊德"))
                    if avail:
                        pos = analyzer.grid_to_coords((3, -1))
                        script_tool.click_unscaled(pos[0], pos[1])
                        time.sleep(1)
                        skill_setup_light_roid = True
                        continue
                    else:
                        logger.error("Light roid not available, please check!")
                        # alert_user()
                        # script_tool.pause()
                        continue

                if not skill_setup_wood_roid2:
                    _, avail = analyzer.test_position_and_avail(4, analyzer.name_to_id("第七王子‧ 洛伊德"))
                    if avail:
                        pos = analyzer.grid_to_coords((4, -1))
                        script_tool.click_unscaled(pos[0], pos[1])
                        time.sleep(1)
                        script_tool.click_unscaled(440, 920)  # skill opt 2
                        time.sleep(0.5)
                        script_tool.click_unscaled(280, 1200)  # confirm
                        time.sleep(1)
                        skill_setup_wood_roid2 = True
                        skill_setup = True
                        continue
                    else:
                        logger.error("Wood roid 2 not available, please check!")
                        # alert_user()
                        # script_tool.pause()
                        continue

            # if skill 2 of the 第七王子‧ 洛伊德 is available, use it
            if (
                not skill_used_5_2 and
                analyzer.test_position_and_avail(5, analyzer.name_to_id("第七王子‧ 洛伊德"))[1] and
                analyzer.test_double_skill_avail(5)[1]
            ):
                pos = analyzer.grid_to_coords((5, -1))
                script_tool.click_unscaled(pos[0], pos[1])
                time.sleep(1)
                script_tool.click_unscaled(440, 920)  # skill opt 2
                time.sleep(0.5)
                script_tool.click_unscaled(280, 1200)  # confirm
                time.sleep(1)
                skill_used_5_2 = True
                continue

            # if skill 2 of 川尻浩作 is available, use it
            if (
                not skill_used_1_2 and
                analyzer.test_position_and_avail(1, analyzer.name_to_id("川尻浩作"))[1] and
                analyzer.test_double_skill_avail(1)[1]
            ):
                pos = analyzer.grid_to_coords((1, -1))
                script_tool.click_unscaled(pos[0], pos[1])
                time.sleep(1)
                script_tool.click_unscaled(440, 820)  # skill opt 2
                time.sleep(0.5)
                script_tool.click_unscaled(280, 1200)  # confirm
                time.sleep(1)
                skill_used_1_2 = True
                continue

            if (
                not skill_used_2_2 and
                analyzer.test_position_and_avail(2, analyzer.name_to_id("川尻浩作"))[1] and
                analyzer.test_double_skill_avail(2)[1]
            ):
                pos = analyzer.grid_to_coords((2, -1))
                script_tool.click_unscaled(pos[0], pos[1])
                time.sleep(1)
                script_tool.click_unscaled(440, 820)  # skill opt 2
                time.sleep(0.5)
                script_tool.click_unscaled(280, 1200)  # confirm
                time.sleep(1)
                skill_used_2_2 = True
                continue

            # all skills used or no skill can be used
            logger.error("No skill can be used in battle, please check!")
            alert_user()
            script_tool.pause()
            continue

        if script_tool.find_template_from_screen(templates["is_empty_coleader"]):
            script_tool.click_unscaled(800, 480)  # position of empty coleader slot
            logger.info("found empty coleader")
            time.sleep(0.5)
            continue

        # if script_tool.find_template_and_click([templates["coleader_terry"], templates["confirm_coleader"]]):
        found_coleader, coord = analyzer.test_choose_coleader("第七王子‧ 洛伊德")
        if found_coleader:
            script_tool.click_unscaled(coord[0], coord[1])
            time.sleep(0.5)
            continue

        if script_tool.find_template_and_click([templates["confirm_coleader"]]):
            time.sleep(1)
            continue

        if script_tool.find_template_and_click(
            [templates["confirm_to_battle"], templates["confirm_to_battle_high"]],
            time_sleep=10
        ):
            # reset flags for next battle
            chrono_ined = False
            skill_setup = False
            skill_setup_wood_roid1 = False
            skill_setup_wood_roid2 = False
            skill_setup_light_roid = False
            skill_used_1_2 = False
            skill_used_2_2 = False
            skill_used_5_2 = False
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
