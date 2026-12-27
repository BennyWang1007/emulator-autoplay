import os
import time

from script_kit import ScriptTool, Box, Template
from utils import Logger

CAT_DIR = os.path.join(os.path.dirname(__file__), "cat")


def load_templates(script_tool):
    """Load all templates with structured arguments."""
    return {
        "yes_start_explore": script_tool.load_template(
            path=os.path.join(CAT_DIR, "yes_start_explore_at560,544_size104,72.png"),
            scan_area=Box(560, 544, 104, 72, width_height=True),
            name="yes_start_explore",
        ),
        "yes_start_explore2": script_tool.load_template(
            path=os.path.join(CAT_DIR, "yes_start_explore_at576,536_size72,64.png"),
            scan_area=Box(576, 536, 72, 64, width_height=True),
            name="yes_start_explore2",
        ),
        "energyA": script_tool.load_template(
            path=os.path.join(CAT_DIR, "energy_a_at656,576_size80,80.png"),
            scan_area=Box(656, 576, 80, 80, width_height=True),
            name="energyA",
        ),
        "energyB": script_tool.load_template(
            path=os.path.join(CAT_DIR, "energy_b_at760,576_size88,80.png"),
            scan_area=Box(760, 576, 88, 80, width_height=True),
            name="energyB",
        ),
        "energyC": script_tool.load_template(
            path=os.path.join(CAT_DIR, "energy_c_at872,576_size88,80.png"),
            scan_area=Box(872, 576, 88, 80, width_height=True),
            name="energyC",
        ),
        "accept_use_energy": script_tool.load_template(
            path=os.path.join(CAT_DIR, "yes_use_energy_at544,608_size104,80.png"),
            scan_area=None,
            name="accept_use_energy",
        ),
        "yes_replace_worker": script_tool.load_template(
            # path=os.path.join(CAT_DIR, "yes_replace_worker_at576,608_size72,64.png"),
            path=os.path.join(CAT_DIR, "yes_replace_worker_at576,584_size72,64.png"),
            scan_area=Box(576, 584, 72, 64, width_height=True),
            name="yes_replace_worker",
        ),
        "popup_box_edge": script_tool.load_template(
            path=os.path.join(CAT_DIR, "after_use_energy_at320,328_size960,56.png"),
            scan_area=None,
            name="popup_box_edge",
        ),
        "accept_bonus_reward": script_tool.load_template(
            path=os.path.join(CAT_DIR, "accept_bonus_reward_at1224,96_size176,56.png"),
            scan_area=Box(1224, 96, 176, 56, width_height=True),
            name="accept_bonus_reward",
        ),
        "explore_result": script_tool.load_template(
            path=os.path.join(CAT_DIR, "explore_result.png"),
            scan_area=None,
            name="explore_result",
        ),
        "re_explore": script_tool.load_template(
            path=os.path.join(CAT_DIR, "re-explore_at1480,96_size96,72.png"),
            scan_area=Box(1480, 96, 96, 72, width_height=True),
            name="re_explore",
        ),
        "re_explore2": script_tool.load_template(
            path=os.path.join(CAT_DIR, "re-explore2_at1480,96_size96,72.png"),
            scan_area=Box(1480, 96, 96, 72, width_height=True),
            name="re_explore2",
        ),
    }


def main() -> None:
    scale_factor = 0.5

    script_tool = ScriptTool(scale_factor=scale_factor)
    script_tool.random_offset = False
    # script_tool.logger.show_debug = True

    logger = Logger(__name__)

    logger.info("Start loading templates")
    templates = load_templates(script_tool)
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
