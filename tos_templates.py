"""Old import location, kept until the old scripts are archived."""
from autoplay.core import templates
from autoplay.core.script_tool import ScriptTool
from autoplay.core.templates import Template
from autoplay.games.tos import ASSET_DIR


def load_templates(script_tool: ScriptTool) -> dict[str, Template]:
    return templates.load_templates(ASSET_DIR, script_tool.scale_factor)
