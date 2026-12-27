import os
import sys
import time


from script_kit import ScriptTool, Box, MatLike

# sys.path.append('tos_auto_play')
from utils import Logger


TOS_DIR = os.path.join(os.path.dirname(__file__), "tos_material/")

TOS_SAMSUNG_DIR = os.path.join(os.path.dirname(__file__), "tos_material/for_samsung/")
# print(TOS_DIR)


def find_and_click(script_tool: ScriptTool, template: MatLike | list[MatLike],
                   area: Box | None = None, sleep_time: float = 0.5,
                   found_msg: str | None = None) -> bool:
    if script_tool.find_image_center_from_screen(template, scan_area=area):
        script_tool.click_found()
        # x, y = script_tool.found_pos
        # script_tool.click(x / multiplier, y / multiplier)
        if found_msg:
            print(f"{found_msg}")
            # print(f"found {found_msg} at {x / multiplier}, {y / multiplier}")
        time.sleep(sleep_time)
        return True
    return False


def load_templates(script_tool: ScriptTool):
    """Load all templates with structured arguments."""
    return {
        "terry": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "terry_icon_at40,1048_size112,80.png"),
            scan_area=Box(40, 1048, 112, 80, width_height=True),
            name="terry"
        ),
        "魔滅": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "mormie_icon_at224,1056_size112,80.png"),
            scan_area=Box(224, 1056, 112, 80, width_height=True),
            name="魔滅"
        ),
        # "empty_coleader": script_tool.load_template(
        #     path=os.path.join(TOS_SAMSUNG_DIR, "empty_coleader_at736,412_size136,140.png"),
        #     scan_area=Box(736, 412, 136, 140, width_height=True),
        #     name="empty_coleader"
        # ),
        "is_empty_coleader": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "is_empty_coleader_at864,1688_size184,120.png"),
            scan_area=Box(864, 1688, 184, 120, True),
            name="is_empty_coleader"
        ),
        "coleader_terry": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "coleader_terry_atx64_size80,176.png"),
            scan_area=Box(64, 0, 80, 2408, True),
            name="coleader_terry"
        ),
        "confirm_coleader": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "confirm_coleader_at752,988_size160,48.png"),
            scan_area=Box(752, 988, 160, 48, True),
            name="confirm_coleader"
        ),
        "confirm_to_battle": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "confirm_to_battle_at800,2264_size176,64.png"),
            scan_area=Box(800, 2264, 176, 64, True),
            name="confirm_to_battle"
        ),
        "bronze_card": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "bronze_card_icon.png"),
            scan_area=Box(80, 1240, 960, 600, width_height=True),
            name="bronze_card"
        ),
        "silver_card": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "silver_card_icon.png"),
            scan_area=Box(80, 1240, 960, 600, width_height=True),
            name="silver_card"
        ),
        "platinum_card": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "platinum_card_icon.png"),
            scan_area=Box(80, 1240, 960, 600, width_height=True),
            name="platinum_card"
        ),
        "play_again": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "play_again_at780,1160_size192,64.png"),
            scan_area=Box(780, 1160, 192, 64, True),
            name="play_again"
        ),
        "use_max_potion": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "max_potion2.png"),
            scan_area=None,
            name="use_max_potion"
        ),
        "confirm_use_potion": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "confirm_use_potion_at248,1864_size176,64.png"),
            scan_area=None,
            name="confirm_use_potion"
        ),
        "stamina_recovered": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "stamina_restored_at456,1072_size200,64.png"),
            scan_area=None,
            name="stamina_recovered"
        ),
        "level_up": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "level_up_at464,1068_size232,64.png"),
            scan_area=Box(464, 1068, 232, 64, True),
            name="level_up"
        ),
        "terry_activated": script_tool.load_template(
            path=os.path.join(TOS_SAMSUNG_DIR, "terry_activated_at16,1064_size160,108.png"),
            scan_area=Box(16, 1064, 160, 108, True),
            name="terry_activated"
        )
    }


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

    # terry_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "terry_icon_at40,1048_size112,80.png"),
    #     scan_area=Box(40, 1048, 112, 80, width_height=True),
    #     name="terry"
    # )
    # 魔滅_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "mormie_icon_at224,1056_size112,80.png"),
    #     scan_area=Box(224, 1056, 112, 80, width_height=True),
    #     name="魔滅"
    # )

    # # empty_coleader_template = script_tool.load_template(
    # #     path=os.path.join(TOS_DIR, "empty_coleader_at736,412_size136,140.png"),
    # #     scan_area=Box(736, 412, 136, 140, width_height=True),
    # #     name="empty_coleader"
    # # )

    # is_empty_coleader_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "is_empty_coleader_at864,1688_size184,120.png"),
    #     scan_area=Box(864, 1688, 184, 120, True),
    #     name="is_empty_coleader"
    # )

    # coleader_terry_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "coleader_terry_atx64_size80,176.png"),
    #     scan_area=Box(64, 0, 80, 2408, True),
    #     name="coleader_terry"
    # )
    # confirm_coleader_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "confirm_coleader_at752,988_size160,48.png"),
    #     scan_area=Box(752, 988, 160, 48, True),
    #     name="confirm_coleader"
    # )
    # confirm_to_battle_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "confirm_to_battle_at800,2264_size176,64.png"),
    #     scan_area=Box(800, 2264, 176, 64, True),
    #     name="confirm_to_battle"
    # )

    # drop_item_area = Box(80, 1240, 960, 600, width_height=True)
    # bronze_card_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "bronze_card_icon.png"),
    #     scan_area=drop_item_area,
    #     name="bronze_card"
    # )
    # silver_card_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "silver_card_icon.png"),
    #     scan_area=drop_item_area,
    #     name="silver_card"
    # )
    # # TODO: gold card template
    # # gold_card_template = script_tool.load_template(
    # #     path=os.path.join(TOS_DIR, "gold_card_icon.png"),
    # #     scan_area=drop_item_area,
    # #     name="gold_card"
    # # )
    # platinum_card_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "platinum_card_icon.png"),
    #     scan_area=drop_item_area,
    #     name="platinum_card"
    # )
    # item_lists = [bronze_card_template, silver_card_template, platinum_card_template]

    # # play_again_template = script_tool.load_template(
    # #     path=os.path.join(TOS_SAMSUNG_DIR, "play_again_at780,1160_size192,64.png"),
    # #     scan_area=Box(780, 1160, 192, 64, width_height=True),
    # #     name="play_again"
    # # )
    # play_again_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "play_again_at780,1160_size192,64.png"),
    #     scan_area=Box(780, 1160, 192, 64, True),
    #     name="play_again"
    # )

    # use_max_potion_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "max_potion2.png"),
    #     scan_area=None,
    #     name="use_max_potion"
    # )
    # confirm_use_potion_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "confirm_use_potion_at248,1864_size176,64.png"),
    #     scan_area=None,
    #     name="confirm_use_potion"
    # )
    # stamina_recovered_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "stamina_restored_at456,1072_size200,64.png"),
    #     scan_area=None,
    #     name="stamina_recovered"
    # )

    # # level_up_template = script_tool.load_template(
    # #     path=os.path.join(TOS_SAMSUNG_DIR, "level_up_at464,1068_size232,64.png"),
    # #     scan_area=Box(464, 1068, 232, 64, width_height=True),
    # #     name="level_up"
    # # )
    # level_up_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "level_up_at464,1068_size232,64.png"),
    #     scan_area=Box(464, 1068, 232, 64, True),
    #     name="level_up"
    # )

    # terry_activated_template = script_tool.load_template(
    #     path=os.path.join(TOS_SAMSUNG_DIR, "terry_activated_at16,1064_size160,108.png"),
    #     scan_area=Box(16, 1064, 160, 108, True),
    #     name="terry_activated"
    # )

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

        # if script_tool.find_template_and_click([terry_template, 魔滅_template]):
        if script_tool.find_template_and_click([templates["terry"], templates["魔滅"]]):
            continue

        # if script_tool.find_template_from_screen(is_empty_coleader_template):
        if script_tool.find_template_from_screen(templates["is_empty_coleader"]):
            script_tool.click_unscaled(964, 640)  # position of empty coleader slot
            # print("found empty coleader")
            logger.info("found empty coleader")
            time.sleep(0.5)
            continue

        # if script_tool.find_template_and_click([coleader_terry_template, confirm_coleader_template]):
        if script_tool.find_template_and_click([templates["coleader_terry"], templates["confirm_coleader"]]):
            continue

        # if script_tool.find_template_and_click(confirm_to_battle_template, time_sleep=5):
        if script_tool.find_template_and_click(templates["confirm_to_battle"], time_sleep=5):
            # print(f"Start battle, progress: {cur_play_times}/{max_play_times}")
            logger.debug(f"Start battle, progress: {cur_play_times}/{max_play_times}")
            continue

        if script_tool.find_template_and_click(item_lists, time_sleep=5):
            # print(f"Finish, progress: {cur_play_times}/{max_play_times}")
            logger.debug(f"Finish, progress: {cur_play_times}/{max_play_times}")
            cur_play_times += 1
            continue

        if found_potion:
            # if script_tool.find_template_and_click(confirm_use_potion_template):
            if script_tool.find_template_and_click(templates["confirm_use_potion"]):
                found_potion = False
                continue

        # if find_and_click(script_tool, use_max_potion_template, found_msg="found use max potion", sleep_time=2):
        # if script_tool.find_template_and_click(use_max_potion_template, time_sleep=2):
        if script_tool.find_template_and_click(templates["use_max_potion"], time_sleep=2):
            if cur_potion_usage >= max_potion_usage:
                # print("No enough stamina potion")
                logger.warning("No enough stamina potion")
                sys.exit(0)

            cur_potion_usage += 1
            # print(f"Use stamina potion, progress: {cur_potion_usage}/{max_potion_usage}")
            logger.debug(f"Use stamina potion, progress: {cur_potion_usage}/{max_potion_usage}")
            found_potion = True
            continue

        # if find_and_click(script_tool, play_again_template, play_again_area, found_msg="found play again"):
        # if script_tool.find_template_and_click(play_again_template):
        #     continue

        # if find_and_click(script_tool, stamina_recovered_template, found_msg="found stamina recovered"):
        # if script_tool.find_template_and_click(stamina_recovered_template):
        #     continue

        # if find_and_click(script_tool, level_up_template, level_up_area, found_msg="found level up"):
        # if script_tool.find_template_and_click([play_again_template, stamina_recovered_template, level_up_template]):
        if script_tool.find_template_and_click(
            [templates["play_again"], templates["stamina_recovered"], templates["level_up"]]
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
        # if script_tool.find_template_from_screen(terry_activated_template):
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
