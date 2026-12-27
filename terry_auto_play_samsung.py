import os
import time

import cv2

from script_kit import ScriptTool, Box, MatLike

TOS_DIR = os.path.join(os.path.dirname(__file__), "tos_material/")

TOS_SAMSUNG_DIR = os.path.join(os.path.dirname(__file__), "tos_material/for_samsung/")
# print(TOS_DIR)


multiplier: float = 1.0


def tranform_screenshot(screenshot: MatLike) -> MatLike:
    global multiplier
    if screenshot.shape[1] != 900:
        # make the width fixed to 900 and discard edges
        multiplier = 900 / screenshot.shape[1]
        # print(f"multiplier: {multiplier}")
        new_height = int(screenshot.shape[0] * multiplier)
        screenshot = cv2.resize(screenshot, (900, new_height), interpolation=cv2.INTER_AREA)
        # if new_height > 1600:
        #     start = (new_height - 1600) // 2
        #     screenshot = screenshot[start:start+1600]
    return screenshot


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

    script_tool = ScriptTool(scale_factor=0.5)
    script_tool.random_offset = False
    # script_tool.loose_area_search = True

    terry_template = script_tool.load_template(TOS_SAMSUNG_DIR + "terry_icon_at28,1060_size124,116.png")
    terry_area = Box(28, 1060, 124, 116, width_height=True)

    # empty_coleader_template = script_tool.load_template(TOS_DIR + "empty_coleader_at736,412_size136,140.png")
    # empty_coleader_area = Box(736, 412, 136, 140, width_height=True)

    is_empty_coleader_template = script_tool.load_template(TOS_SAMSUNG_DIR + "is_empty_coleader_at880,1696_size160,200.png")
    is_empty_coleader_area = Box(880, 1696, 160, 200, width_height=True)

    coleader_terry_template = script_tool.load_template(TOS_SAMSUNG_DIR + "coleader_terry_atx64_size80,176.png")
    coleader_terry_area = Box(64, 0, 80, 2408, width_height=True)

    confirm_coleader_template = script_tool.load_template(TOS_SAMSUNG_DIR + "confirm_coleader_at752,988_size160,48.png")
    confirm_coleader_area = Box(752, 988, 160, 48, width_height=True)

    confirm_to_battle_template = script_tool.load_template(TOS_SAMSUNG_DIR + "confirm_to_battle_at800,2264_size176,64.png")
    confirm_to_battle_area = Box(800, 2264, 176, 64, width_height=True)

    silver_card_template = script_tool.load_template(TOS_SAMSUNG_DIR + "silver_card_icon.png")
    bronze_card_template = script_tool.load_template(TOS_DIR + "bronze_card_icon.png")
    # TODO: gold card template
    # gold_card_template = script_tool.load_template(TOS_DIR + "gold_card_icon.png")
    platinum_card_template = script_tool.load_template(TOS_SAMSUNG_DIR + "platinum_card_icon.png")
    item_lists = [bronze_card_template, silver_card_template, platinum_card_template]
    drop_item_area = Box(80, 1240, 960, 600, width_height=True)

    play_again_template = script_tool.load_template(TOS_SAMSUNG_DIR + "play_again_at780,1160_size192,64.png")
    play_again_area = Box(780, 1160, 192, 64, width_height=True)

    use_max_potion_template = script_tool.load_template(TOS_SAMSUNG_DIR + "max_potion.png")
    confirm_use_potion_template = script_tool.load_template(TOS_SAMSUNG_DIR + "confirm_use_potion_at248,1864_size176,64.png")
    stamina_recovered_template = script_tool.load_template(TOS_SAMSUNG_DIR + "stamina_restored_at456,1072_size200,64.png")

    level_up_template = script_tool.load_template(TOS_SAMSUNG_DIR + "level_up_at464,1068_size232,64.png")
    level_up_area = Box(464, 1068, 232, 64, width_height=True)

    """ ------------------ Main Loop ------------------ """
    found_potion = False

    # max_play_times = 100
    if max_play_times is None:
        max_play_times = 100
    cur_play_times = 1

    max_potion_usage = 10
    cur_potion_usage = 0

    while cur_play_times <= max_play_times:

        if script_tool.quit:
            break

        if script_tool.paused:
            time.sleep(0.1)
            continue

        script_tool.screencap()  # at average 2.1 seconds for Samsung phone

        # script_tool.original_screen = tranform_screenshot(script_tool.original_screen)
        # script_tool.process_screen()

        # print(f"original screenshot shape: {script_tool.original_screen.shape}")
        # print(f"screenshot shape: {script_tool.screen.shape}")

        # script_tool.show_image(script_tool.screen, "tranformed screenshot")

        # time.sleep(0.5)
        # continue

        if find_and_click(script_tool, terry_template, terry_area, found_msg="found terry"):
            continue

        if script_tool.find_image_center_from_screen(is_empty_coleader_template, scan_area=is_empty_coleader_area):
            # script_tool.click_unscaled(804, 480)  # position of empty coleader slot
            script_tool.click_unscaled(964, 640)  # position of empty coleader slot
            print("found empty coleader")
            time.sleep(0.5)
            continue

        if find_and_click(script_tool, coleader_terry_template, coleader_terry_area, found_msg="found coleader terry"):
            continue

        if find_and_click(script_tool, confirm_coleader_template, confirm_coleader_area, found_msg="found confirm coleader"):
            continue

        if find_and_click(script_tool, confirm_to_battle_template, confirm_to_battle_area, found_msg="found confirm to battle"):
            print(f"Start battle, progress: {cur_play_times}/{max_play_times}")
            continue

        if script_tool.find_image_center_from_screen(item_lists, scan_area=drop_item_area):
            script_tool.click_found()
            # print("found drop items")
            time.sleep(5)
            print(f"Finish, progress: {cur_play_times}/{max_play_times}")
            cur_play_times += 1
            continue

        if found_potion:
            if find_and_click(script_tool, confirm_use_potion_template, found_msg="found confirm use potion"):
                found_potion = False
                continue

        if find_and_click(script_tool, use_max_potion_template, found_msg="found use max potion", sleep_time=2):
            if cur_potion_usage >= max_potion_usage:
                print("No enough stamina potion")
                sys.exit(0)
            cur_potion_usage += 1
            print(f"Use stamina potion, progress: {cur_potion_usage}/{max_potion_usage}")
            found_potion = True
            continue

        if find_and_click(script_tool, play_again_template, play_again_area, found_msg="found play again"):
            continue

        if find_and_click(script_tool, stamina_recovered_template, found_msg="found stamina recovered"):
            continue

        if find_and_click(script_tool, level_up_template, level_up_area, found_msg="found level up"):
            continue

        time.sleep(1)


if __name__ == "__main__":
    # let the first argunment be the max play times
    import sys
    if len(sys.argv) > 1:
        main(int(sys.argv[1]))
    else:
        main()
