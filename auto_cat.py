
import keyboard as kb
import os
import time

# import cv2
# from cv2.typing import MatLike

import battle_cat as bc
from autoplay.core.templates import load_templates
from script_kit import ScriptTool, timeit, Template

print("auto_cat.py")

SCALEFACTOR = 0.5

CAT_DIR = os.path.join(os.path.dirname(__file__), "cat")


@timeit
def load_template(script_tool: ScriptTool) -> dict[str, Template]:
    return load_templates(CAT_DIR, script_tool.scale_factor)


X0, X1 = 425, 1158
Y0, Y1 = 690, 820
CAT_POS: list[tuple[int, int]] = [((X1 - X0) * i // 4 + X0, (Y1 - Y0) * j + Y0) for j in range(2) for i in range(5)]
cat_pos_to_idx = {pos: i for i, pos in enumerate(CAT_POS)}


def click_adb(x, y):
    os.system(f"adb shell input tap {x} {y}")


def main() -> None:

    # click_cat_indices = [1, 2, 3, 4, 5, 6, 7, 8] # default: 0-9
    AUTO_CAT = False
    AUTO_CAT = True
    cat_priority = [1, 3, 8, 5, 6, 7, 9, 2, 0, 4]  # sorted by priority 通用
    # cat_priority = [2, 3, 9, 7, 8, 6, 5, 4, 0]  # sorted by priority 通用2
    click_queue: list[tuple[int, int]] = []

    script_tool = ScriptTool(scale_factor=SCALEFACTOR)
    templates: dict[str, Template | list[Template]] = load_template(script_tool)

    templates["conversation_box"] = [templates["conversation_box"], templates["conversation_box_2"]]

    click_names = ["back_to_map", "start_battle"]
    templates["click_list"] = [templates[name] for name in click_names]

    click_cat_pos = [CAT_POS[i] for i in cat_priority]

    # money_lv1_names = ["money_lv1", "money_lv1_2"]
    # money_lv1_grays = [templates[name] for name in money_lv1_names]
    templates["money_lv1"] = [templates["money_lv1"], templates["money_lv1_2"]]

    # conversation_box_names = ["conversation_box", "conversation_box_2"]
    # conversation_box_grays = [templates[name] for name in conversation_box_names]
    # conversation_box = Box(325, 560, 948, 38, width_height=True)

    # first_finish_names = ["first_finish"]
    # first_finish_grays: list[MatLike] = [templates[name] for name in first_finish_names]
    # first_finish_box = Box(580, 580, 1020, 690)

    # recover_stamina_names = ["yes_recover_stamina"]
    recover_stamina_names = ["yes_button", "yes_recover_stamina"]
    # recover_stamina_grays = [templates[name] for name in recover_stamina_names]
    # recover_stamina_box = Box(480, 540, 710, 640)
    templates["recover_stamina"] = [templates[name] for name in recover_stamina_names]

    unable_continue_names = ["unable_continue", "unable_continue_recover"]
    # unable_continue_grays = [templates[name] for name in unable_continue_names]
    # unable_continue_box = Box(520, 344, 544, 56, width_height=True)
    templates["unable_continue"] = [templates[name] for name in unable_continue_names]

    # add listener that if f7 is pressed, turn on/off auto cat
    def on_f7(event):
        nonlocal AUTO_CAT
        AUTO_CAT = not AUTO_CAT
        print(f"AUTO_CAT: {AUTO_CAT}")

    kb.on_press_key("f7", on_f7)

    while True:

        if script_tool.quit:
            break

        if script_tool.paused:
            time.sleep(0.1)
            continue

        click_queue = []

        # # finish the click queue first
        # if len(click_queue) > 0:
        #     tx, ty = click_queue.pop(0)
        #     sk.adb_click(tx, ty)
        #     time.sleep(0.1)
        #     continue

        script_tool.screencap()

        # if script_tool.find_image_center_from_screen(first_finish_grays, scan_area=first_finish_box):
        if script_tool.find_template_from_screen(templates["first_finish"]):
            script_tool.logger.info("Finish one level -> Pause")
            script_tool.pause()
            continue

        # if script_tool.find_image_center_from_screen(unable_continue_grays, scan_area=unable_continue_box):
        if script_tool.find_template_from_screen(templates["unable_continue"]):
            script_tool.logger.info("Unable to continue -> Pause")
            script_tool.pause()
            continue

        # if script_tool.find_image_center_from_screen(recover_stamina_grays, scan_area=recover_stamina_box):
        if script_tool.find_template_from_screen(templates["recover_stamina"]):
            script_tool.click_found()
            time.sleep(0.5)
            continue

        # if script_tool.find_image_center_from_screen(click_grays):
        if script_tool.find_template_from_screen(templates["click_list"]):
            script_tool.click_found()
            time.sleep(0.5)
            continue

        # if script_tool.find_image_center_from_screen(conversation_box_grays, scan_area=conversation_box):
        if script_tool.find_template_from_screen(templates["conversation_box"]):
            # print("conversation box found")
            script_tool.click_center()
            time.sleep(0.5)
            continue

        # if not in battle, skip
        if not script_tool.find_template_from_screen(templates["pause_button"]):
            time.sleep(0.3)
            # print("nothing found")
            continue

        # ------------ in battle ---------------
        if AUTO_CAT:
            screen = script_tool.original_screen
            budget, max_budget = bc.get_budgets(screen)
            # print(f"Budget: {budget}/{max_budget}")
            slot_prices = bc.get_slot_prices(screen)
            for idx in cat_priority:
                if slot_prices[idx] == 0 or slot_prices[idx] > budget:
                    continue
                if idx not in click_queue:
                    click_queue.append(CAT_POS[idx])
                    budget -= slot_prices[idx]
                    if budget <= 0:
                        break

        if script_tool.find_template_from_screen(templates["money_lv1"]):
            script_tool.click_found()
            time.sleep(0.5)
            continue

        if AUTO_CAT:
            # print("queue: ", click_queue)
            # for x, y in click_queue:
            #     script_tool.click_unscaled(x, y)
            #     # click_adb(x, y)
            #     print(f"clicking cat {cat_pos_to_idx[(x, y)]}")
            #     time.sleep(0.05)
            # script_tool.logger.info("deploying cats")
            # script_tool.click_in_order_unscaled(click_cat_pos)
            if len(click_queue) == 0:
                # print("click queue is empty")
                time.sleep(0.1)
                continue
            # print("click queue: ", click_queue)
            script_tool.click_in_order_unscaled(click_queue)
            continue

        time.sleep(0.1)


if __name__ == "__main__":
    main()
