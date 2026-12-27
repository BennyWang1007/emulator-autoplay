"""Tower of Saviors templates; they are described in tos_material/templates.toml."""
import os

from autoplay.core import templates
from script_kit import ScriptTool, Template


TOS_DIR = os.path.join(os.path.dirname(__file__), "tos_material")


def load_templates(script_tool: ScriptTool) -> dict[str, Template]:
    return templates.load_templates(TOS_DIR, script_tool.scale_factor)
