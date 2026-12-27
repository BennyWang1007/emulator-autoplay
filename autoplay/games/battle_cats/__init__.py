"""The Battle Cats (貓咪大戰爭), on a 1600x900 screen."""
from pathlib import Path

ASSET_DIR = Path(__file__).parent / "assets"


def prepare(tool) -> None:
    """Settings of the ScriptTool that this game needs."""
    tool.hold_ms = 100          # a tap released at once is often missed, up to ten times in a row
    tool.ignore_dimmed = True   # buttons behind a window can still be seen, but not pressed
