import os
import time

from autoplay.core.templates import load_templates
from script_kit import ScriptTool, Template
from utils import Logger

CAT_DIR = os.path.join(os.path.dirname(__file__), "cat")


def main() -> None:
    scale_factor = 0.5

    script_tool = ScriptTool(scale_factor=scale_factor)
    script_tool.random_offset = False
    # script_tool.logger.show_debug = True

    logger = Logger(__name__)

    logger.info("Start loading templates")
    templates = load_templates(CAT_DIR, script_tool.scale_factor)
    energy_templates: list[Template] = [
        templates["energyC"], templates["energyB"], templates["energyA"]
    ]

    logger.info("Start main loop")
    sleep_time = 0.5

    while True:
        if script_tool.quit:
            break

        if script_tool.paused:
            time.sleep(0.1)
            continue

        script_tool.screencap()

        if script_tool.find_template_and_click(templates["yes_start_explore"], sleep_time):
            logger.info("Found yes_start_explore")
            continue

        if script_tool.find_template_and_click(templates["yes_start_explore2"], sleep_time):
            logger.info("Found yes_start_explore2")
            continue

        if script_tool.find_template_and_click(templates["accept_use_energy"], sleep_time):
            logger.info("Found accept_use_energy")
            continue

        if script_tool.find_template_and_click(templates["yes_replace_worker"], sleep_time):
            logger.info("Found yes_replace_worker")
            continue

        if script_tool.find_template_and_click(energy_templates):
            logger.info("Found energy")
            continue

        if script_tool.find_template_and_click(templates["energyA"], sleep_time):
            logger.info("Found energyA")
            continue

        if script_tool.find_template_and_click(templates["accept_bonus_reward"], sleep_time):
            logger.info("Found accept_bonus_reward")
            continue

        if script_tool.find_template_and_click(templates["explore_result"], sleep_time):
            logger.info("Found explore_result")
            continue

        if script_tool.find_template_and_click(
            [templates["re_explore"], templates["re_explore2"]],
            sleep_time
        ):
            logger.info("Found re_explore")
            continue

        if script_tool.find_template_and_click(templates["popup_box_edge"], sleep_time):
            logger.info("Found popup_box_edge")
            continue

        # click middle of the screen
        script_tool.click_unscaled(800, 570)
        time.sleep(2)


if __name__ == "__main__":
    main()
