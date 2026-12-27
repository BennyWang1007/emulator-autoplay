import os
import time

from script_kit import Box, ScriptTool


TOS_DIR = os.path.join(os.path.dirname(__file__), "tos_material/")

TOS_SAMSUNG_DIR = os.path.join(os.path.dirname(__file__), "tos_material/for_samsung/")
# print(TOS_DIR)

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

    # terry_template = script_tool.load_template(TOS_SAMSUNG_DIR + "terry_icon_at28,1060_size124,116.png")
    # terry_area = Box(28, 1060, 124, 116, width_height=True)
    # terry_template: Template = Template(
    #     path=TOS_SAMSUNG_DIR + "terry_icon_at28,1060_size124,116.png",
    #     scan_area=Box(28, 1060, 124, 116, width_height=True),
    #     scale_factor=scale_factor,
    #     name="terry"
    # )
    terry_template = script_tool.load_template(TOS_SAMSUNG_DIR + "terry_icon_at40,1048_size112,80.png", Box(40, 1048, 112, 80, width_height=True), "terry")
    魔滅_template = script_tool.load_template(TOS_SAMSUNG_DIR + "mormie_icon_at224,1056_size112,80.png", Box(224, 1056, 112, 80, width_height=True), "魔滅")

    # empty_coleader_template = script_tool.load_template(TOS_DIR + "empty_coleader_at736,412_size136,140.png")
    # empty_coleader_area = Box(736, 412, 136, 140, width_height=True)

    # is_empty_coleader_template = script_tool.load_template(TOS_SAMSUNG_DIR + "is_empty_coleader_at880,1696_size160,200.png")
    # is_empty_coleader_area = Box(880, 1696, 160, 200, width_height=True)
    is_empty_coleader_template = script_tool.load_template(TOS_SAMSUNG_DIR + "is_empty_coleader_at864,1688_size184,120.png", Box(864, 1688, 184, 120, True), "is_empty_coleader")

    # coleader_terry_template = script_tool.load_template(TOS_SAMSUNG_DIR + "coleader_terry_atx64_size80,176.png")
    # coleader_terry_area = Box(64, 0, 80, 2408, width_height=True)

    # confirm_coleader_template = script_tool.load_template(TOS_SAMSUNG_DIR + "confirm_coleader_at752,988_size160,48.png")
    # confirm_coleader_area = Box(752, 988, 160, 48, width_height=True)

    # confirm_to_battle_template = script_tool.load_template(TOS_SAMSUNG_DIR + "confirm_to_battle_at800,2264_size176,64.png")
    # confirm_to_battle_area = Box(800, 2264, 176, 64, width_height=True)

    coleader_terry_template = script_tool.load_template(TOS_SAMSUNG_DIR + "coleader_terry_atx64_size80,176.png", Box(64, 0, 80, 2408, True), "coleader_terry")
    confirm_coleader_template = script_tool.load_template(TOS_SAMSUNG_DIR + "confirm_coleader_at752,988_size160,48.png", Box(752, 988, 160, 48, True), "confirm_coleader")
    confirm_to_battle_template = script_tool.load_template(TOS_SAMSUNG_DIR + "confirm_to_battle_at800,2264_size176,64.png", Box(800, 2264, 176, 64, True), "confirm_to_battle")

    drop_item_area = Box(80, 1240, 960, 600, width_height=True)
    bronze_card_template = script_tool.load_template(TOS_SAMSUNG_DIR + "bronze_card_icon.png", drop_item_area, "bronze_card")
    silver_card_template = script_tool.load_template(TOS_SAMSUNG_DIR + "silver_card_icon.png", drop_item_area, "silver_card")
    # TODO: gold card template
    # gold_card_template = script_tool.load_template(TOS_DIR + "gold_card_icon.png")
    platinum_card_template = script_tool.load_template(TOS_SAMSUNG_DIR + "platinum_card_icon.png", drop_item_area, "platinum_card")
    item_lists = [bronze_card_template, silver_card_template, platinum_card_template]

    # play_again_template = script_tool.load_template(TOS_SAMSUNG_DIR + "play_again_at780,1160_size192,64.png")
    # play_again_area = Box(780, 1160, 192, 64, width_height=True)
    play_again_template = script_tool.load_template(TOS_SAMSUNG_DIR + "play_again_at780,1160_size192,64.png", Box(780, 1160, 192, 64, True), "play_again")

    use_max_potion_template = script_tool.load_template(TOS_SAMSUNG_DIR + "max_potion.png", None, "use_max_potion")
    confirm_use_potion_template = script_tool.load_template(TOS_SAMSUNG_DIR + "confirm_use_potion_at248,1864_size176,64.png", None, "confirm_use_potion")
    stamina_recovered_template = script_tool.load_template(TOS_SAMSUNG_DIR + "stamina_restored_at456,1072_size200,64.png", None, "stamina_recovered")

    # level_up_template = script_tool.load_template(TOS_SAMSUNG_DIR + "level_up_at464,1068_size232,64.png")
    # level_up_area = Box(464, 1068, 232, 64, width_height=True)
    level_up_template = script_tool.load_template(TOS_SAMSUNG_DIR + "level_up_at464,1068_size232,64.png", Box(464, 1068, 232, 64, True), "level_up")

    """ ------------------ Main Loop ------------------ """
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

        # script_tool.original_screen = tranform_screenshot(script_tool.original_screen)
        # script_tool.process_screen()

        # print(f"original screenshot shape: {script_tool.original_screen.shape}")
        # print(f"screenshot shape: {script_tool.screen.shape}")

        # script_tool.show_image(script_tool.screen, "tranformed screenshot")

        # time.sleep(0.5)
        # continue

        if script_tool.find_template_and_click([terry_template, 魔滅_template]):
            continue

        # if script_tool.find_image_center_from_screen(is_empty_coleader_template, scan_area=is_empty_coleader_area):
        if script_tool.find_template_from_screen(is_empty_coleader_template):
            script_tool.click_unscaled(964, 640)  # position of empty coleader slot
            print("found empty coleader")
            time.sleep(0.5)
            continue

        # if script_tool.find_template_and_click(coleader_terry_template):
        #     continue

        if script_tool.find_template_and_click([coleader_terry_template, confirm_coleader_template]):
            continue

        if script_tool.find_template_and_click(confirm_to_battle_template):
            print(f"Start battle, progress: {cur_play_times}/{max_play_times}")
            continue

        if script_tool.find_template_and_click(item_lists, time_sleep=5):
            print(f"Finish, progress: {cur_play_times}/{max_play_times}")
            cur_play_times += 1
            continue

        if found_potion:
            if script_tool.find_template_and_click(confirm_use_potion_template):
                found_potion = False
                continue

        if script_tool.find_template_and_click(use_max_potion_template, time_sleep=2):
            if cur_potion_usage >= max_potion_usage:
                print("No enough stamina potion")
                sys.exit(0)
            cur_potion_usage += 1
            print(f"Use stamina potion, progress: {cur_potion_usage}/{max_potion_usage}")
            found_potion = True
            continue

        if script_tool.find_template_and_click([play_again_template, stamina_recovered_template, level_up_template]):
            continue

        time.sleep(1)


if __name__ == "__main__":
    # let the first argunment be the max play times
    import sys
    if len(sys.argv) > 1:
        main(int(sys.argv[1]))
    else:
        main()
