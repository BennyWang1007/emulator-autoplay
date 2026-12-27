
import os

from script_kit import ScriptTool, Box, Template


TOS_DIR = os.path.join(os.path.dirname(__file__), "tos_material/")


def scale_box(
    box: Box,
    scale_factor: float = 0.1,
    min_x: int | None = None,
    min_y: int | None = None,
    max_x: int | None = None,
    max_y: int | None = None,
) -> Box:
    """Expand or contract a box by a fraction of its dimensions.

    Args:
        box: The input bounding box.
        scale_factor: Fraction of width and height to expand on each side
            (e.g., 0.1 increases total width/height by 20%).
        min_x: Optional minimum bound for x1.
        min_y: Optional minimum bound for y1.
        max_x: Optional maximum bound for x2.
        max_y: Optional maximum bound for y2.

    Returns:
        A new scaled Box instance clamped to the specified bounds.
    """
    pad_w = round(box.width * scale_factor)
    pad_h = round(box.height * scale_factor)

    x1 = box.x1 - pad_w
    y1 = box.y1 - pad_h
    x2 = box.x2 + pad_w
    y2 = box.y2 + pad_h

    if min_x is not None:
        x1 = max(x1, min_x)
    if min_y is not None:
        y1 = max(y1, min_y)
    if max_x is not None:
        x2 = min(x2, max_x)
    if max_y is not None:
        y2 = min(y2, max_y)

    return Box(x1, y1, x2, y2, width_height=False)


def expand_box(
    box: Box,
    dx: int = 0,
    dy: int = 0,
    min_x: int | None = None,
    min_y: int | None = None,
    max_x: int | None = None,
    max_y: int | None = None,
) -> Box:
    """Expand the box by fixed pixel amounts dx and dy, clamping to bounds if provided."""
    x1 = box.x1 - dx
    y1 = box.y1 - dy
    x2 = box.x2 + dx
    y2 = box.y2 + dy

    if min_x is not None:
        x1 = max(x1, min_x)
    if min_y is not None:
        y1 = max(y1, min_y)
    if max_x is not None:
        x2 = min(x2, max_x)
    if max_y is not None:
        y2 = min(y2, max_y)

    return Box(x1, y1, x2, y2, width_height=False)


def load_templates(script_tool: ScriptTool) -> dict[str, Template]:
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
            # scan_area=Box(0, 588, 900, 100, width_height=True),  # full screen width
            scan_area=Box(20, 588, 120, 100, width_height=True),
            # path=os.path.join(TOS_DIR, "terry_icon_at20,588_size100,120.png"),
            # scan_area=Box(0, 588, 900, 120, width_height=True),  # full screen width
            # path=os.path.join(TOS_DIR, "terry_icon_at35,600_size90,100.png"),
            # scan_area=Box(0, 600, 900, 100, width_height=True),  # full screen width
            name="terry_skill"
        ),
        "mondana": script_tool.load_template(
            path=TOS_DIR + "mondana_ar172,600_size100,100.png",
            scan_area=Box(172, 600, 100, 100, width_height=True),
            name="mondana"
        ),
        # "tos_icon": script_tool.load_template(
        #     path=TOS_DIR + "tos_icon.png",
        #     scan_area=None,
        #     name="tos_icon"
        # ),
        # "use_max_potion": script_tool.load_template(
        #     path=TOS_DIR + "use_max_potion.png",
        #     scan_area=None,
        #     name="use_max_potion"
        # ),
        "title_screen": script_tool.load_template(
            path=TOS_DIR + "title_screen_at292,1248_size312,88.png",
            scan_area=Box(292, 1248, 312, 88, width_height=True),
            name="title_screen"
        ),
        "is_empty_coleader": script_tool.load_template(
            path=os.path.join(TOS_DIR, "is_empty_coleader_at732,1176_size140,168.png"),
            scan_area=Box(732, 1176, 140, 168, width_height=True),
            name="is_empty_coleader"
        ),
        "is_empty_coleader1": script_tool.load_template(
            path=os.path.join(TOS_DIR, "empty_coleader1_at744,408_size120,120.png"),
            scan_area=scale_box(
                Box(744, 408, 120, 120, width_height=True),
                scale_factor=0.5, min_x=0, min_y=0, max_x=900, max_y=1600,
            ),
            name="is_empty_coleader1"
        ),
        "is_empty_coleader2": script_tool.load_template(
            path=os.path.join(TOS_DIR, "empty_coleader2_at744,408_size120,120.png"),
            scan_area=scale_box(
                Box(744, 408, 120, 120, width_height=True),
                scale_factor=0.5, min_x=0, min_y=0, max_x=900, max_y=1600,
            ),
            name="is_empty_coleader2"
        ),
        "is_empty_coleader3": script_tool.load_template(
            path=os.path.join(TOS_DIR, "empty_coleader3_at744,408_size120,120.png"),
            scan_area=scale_box(
                Box(744, 408, 120, 120, width_height=True),
                scale_factor=0.5, min_x=0, min_y=0, max_x=900, max_y=1600,
            ),
            name="is_empty_coleader3"
        ),
        "is_empty_coleader_new": script_tool.load_template(
            path=os.path.join(TOS_DIR, "empty_coleader_new_at744,384_size120,120.png"),
            scan_area=scale_box(
                Box(744, 384, 120, 120, width_height=True),
                scale_factor=0.5, min_x=0, min_y=0, max_x=900, max_y=1600,
            ),
            name="is_empty_coleader_new"
        ),
        "coleader_terry": script_tool.load_template(
            path=os.path.join(TOS_DIR, "coleader_terry_at_x56_size60,124.png"),
            scan_area=Box(56, 0, 60, 1600, width_height=True),  # full screen height
            name="coleader_terry"
        ),

        # Confirm buttons
        "confirm_coleader": script_tool.load_template(
            # path=os.path.join(TOS_DIR, "confirm_coleader_at620,588_size152,44.png"),
            # scan_area=Box(620, 588, 152, 44, width_height=True),
            path=os.path.join(TOS_DIR, "confirm_coleader_at496,1000_size136,136.png"),
            scan_area=Box(496, 1000, 136, 136, width_height=True),
            name="confirm_coleader"
        ),
        "confirm_to_battle": script_tool.load_template(
            # path=os.path.join(TOS_DIR, "confirm_to_battle_at680,1476_size120,48.png"),
            # scan_area=Box(680, 1476, 120, 48, width_height=True),
            # path=os.path.join(TOS_DIR, "confirm_to_battle_at648,1488_size184,48.png"),
            # scan_area=Box(648, 1488, 184, 48, width_height=True),
            path=os.path.join(TOS_DIR, "confirm_to_battle2_at680,1464_size120,48.png"),
            scan_area=Box(680, 1464, 120, 48, width_height=True),
            name="confirm_to_battle"
        ),
        # it becomes higher if the level has limitation
        "confirm_to_battle_high": script_tool.load_template(
            path=os.path.join(TOS_DIR, "confirm_to_battle_at680,1456_size120,48.png"),
            scan_area=Box(680, 1456, 120, 48, width_height=True),
            name="confirm_to_battle_high"
        ),

        # Card templates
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
        # TODO: Black-gold Card

        # Battle related templates
        "play_again": script_tool.load_template(
            path=os.path.join(TOS_DIR, "play_again_at680,1400_size120,120.png"),
            scan_area=Box(680, 1400, 120, 120, width_height=True),
            name="play_again"
        ),
        "back_to_menu": script_tool.load_template(
            path=os.path.join(TOS_DIR, "back_to_menu_at104,1416_size96,96.png"),
            scan_area=Box(104, 1416, 96, 96, width_height=True),
            name="back_to_menu"
        ),

        # Status recovery related templates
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
        "spirit_potion": script_tool.load_template(
            path=os.path.join(TOS_DIR, "spirit_potion_at144,824_size552,48.png"),
            scan_area=Box(0, 0, 900, 1600, width_height=True),  # full screen
            name="spirit_potion"
        ),
        "skill_lv_up": script_tool.load_template(
            path=os.path.join(TOS_DIR, "skill_lv_up.png"),
            scan_area=None,
            name="skill_lv_up"
        ),

        "first_level_clear": script_tool.load_template(
            path=os.path.join(TOS_DIR, "first_level_clear.png"),
            scan_area=None,
            name="first_level_clear"
        ),
        "joint_operation_level_name_outer": script_tool.load_template(
            path=os.path.join(TOS_DIR, "joint_operation_level_name_outer_at376,1208_size208,48.png"),
            scan_area=Box(0, 0, 900, 1600, width_height=True),  # full screen
            name="level_name"
        ),
        "joint_operation_level_name_inner": script_tool.load_template(
            path=os.path.join(TOS_DIR, "joint_operation_level_name_inner_at224,584_size384,56.png"),
            scan_area=Box(0, 0, 900, 1600, width_height=True),  # full screen
            name="level_name"
        ),
        "health_bar_icon": script_tool.load_template(
            path=os.path.join(TOS_DIR, "health_bar_icon_at32,720_size40,40.png"),
            scan_area=Box(32, 720, 40, 40, width_height=True),
            name="health_bar_icon"
        ),
    }
