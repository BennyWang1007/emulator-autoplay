import os
import time

from script_kit import ScriptTool, Box, MatLike

TOS_DIR = os.path.join(os.path.dirname(__file__), "tos_material/")
print(TOS_DIR)


def find_and_click(script_tool: ScriptTool, template: MatLike | list[MatLike],
                   area: Box | None = None, sleep_time: float = 0.5,
                   found_msg: str | None = None) -> bool:
    if script_tool.find_image_center_from_screen(template, scan_area=area):
        script_tool.click_found()
        # if found_msg:
        #     print(f"found {found_msg}")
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


def main() -> None:

    """ ------------------ Initialize ------------------ """

    script_tool = ScriptTool(scale_factor=0.5)
    script_tool.random_offset = False

    # auto_play_process = subprocess.Popen(["python", "D:/project/tos_auto_play/play_once.py"])

    terry_template = script_tool.load_template(TOS_DIR + "terry_icon_at20,588_size120,100.png")
    terry_area = Box(20, 588, 120, 100, width_height=True)

    # empty_coleader_template = script_tool.load_template(TOS_DIR + "empty_coleader_at736,412_size136,140.png")
    # empty_coleader_area = Box(736, 412, 136, 140, width_height=True)

    is_empty_coleader_template = script_tool.load_template(TOS_DIR + "is_empty_coleader_at732,1176_size140,168.png")
    is_empty_coleader_area = Box(732, 1176, 140, 168, width_height=True)

    coleader_terry_template = script_tool.load_template(TOS_DIR + "coleader_terry_at_x56_size60,124.png")
    coleader_terry_area = Box(56, 0, 60, 1600, width_height=True)

    confirm_coleader_template = script_tool.load_template(TOS_DIR + "confirm_coleader_at620,588_size152,44.png")
    confirm_coleader_area = Box(620, 588, 152, 44, width_height=True)

    confirm_to_battle_template = script_tool.load_template(TOS_DIR + "confirm_to_battle_at680,1476_size120,48.png")
    confirm_to_battle_area = Box(680, 1476, 120, 48, width_height=True)

    silver_card_template = script_tool.load_template(TOS_DIR + "silver_card_icon.png")
    bronze_card_template = script_tool.load_template(TOS_DIR + "bronze_card_icon.png")
    # TODO: gold card template
    # gold_card_template = script_tool.load_template(TOS_DIR + "gold_card_icon.png")
    platinum_card_template = script_tool.load_template(TOS_DIR + "platinum_card_icon.png")
    item_lists = [bronze_card_template, silver_card_template, platinum_card_template]
    drop_item_area = Box(60, 1000, 800, 600, width_height=True)

    play_again_template = script_tool.load_template(TOS_DIR + "play_again_at650,910_size160,60.png")
    play_again_area = Box(650, 910, 160, 60, width_height=True)

    use_max_potion_template = script_tool.load_template(TOS_DIR + "use_max_potion.png")
    confirm_use_potion_template = script_tool.load_template(TOS_DIR + "confirm_use_potion_at220,1368_size120,40.png")
    stamina_recovered_template = script_tool.load_template(TOS_DIR + "stamina_recovered_at372,680_size188,64.png")

    level_up_template = script_tool.load_template(TOS_DIR + "level_up_at380,680_size200,64.png")
    level_up_area = Box(380, 680, 200, 64, width_height=True)

    """ ------------------ Main Loop ------------------ """
    found_potion = False

    max_play_times = 100
    cur_play_times = 1

    while cur_play_times < max_play_times:

        if script_tool.quit:
            break

        if script_tool.paused:
            time.sleep(0.1)
            continue

        script_tool.screencap()

        if find_and_click(script_tool, terry_template, terry_area, found_msg="found terry"):
            continue

        if script_tool.find_image_center_from_screen(is_empty_coleader_template, scan_area=is_empty_coleader_area):
            script_tool.click_unscaled(804, 480)  # position of empty coleader slot
            print("found empty coleader")
            time.sleep(0.5)
            continue

        if find_and_click(script_tool, coleader_terry_template, coleader_terry_area, found_msg="found coleader terry"):
            continue

        if find_and_click(script_tool, confirm_coleader_template, confirm_coleader_area, found_msg="found confirm coleader"):
            continue

        if find_and_click(script_tool, confirm_to_battle_template, confirm_to_battle_area, found_msg="found confirm to battle"):
            cur_play_times += 1
            continue

        if script_tool.find_image_center_from_screen(item_lists, scan_area=drop_item_area):
            script_tool.click_found()
            # print("found drop items")
            time.sleep(5)
            print(f"play times: {cur_play_times}/{max_play_times}")
            continue

        if found_potion:
            if find_and_click(script_tool, confirm_use_potion_template, found_msg="found confirm use potion"):
                found_potion = False
                continue

        if find_and_click(script_tool, use_max_potion_template, found_msg="found use max potion", sleep_time=2):
            found_potion = True
            continue

        if find_and_click(script_tool, play_again_template, play_again_area, found_msg="found play again"):
            continue

        if find_and_click(script_tool, stamina_recovered_template, found_msg="found stamina recovered"):
            continue

        if find_and_click(script_tool, level_up_template, level_up_area, found_msg="found level up"):
            continue

        time.sleep(1)

    # os.system("shutdown /s /t 1")


if __name__ == "__main__":
    main()
