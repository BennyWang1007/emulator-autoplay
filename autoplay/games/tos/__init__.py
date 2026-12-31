"""Tower of Saviors (神魔之塔)."""
from pathlib import Path

from autoplay.config import FROZEN, PROJECT_ROOT

ASSET_DIR = Path(__file__).parent / "assets"
PROFILE_DIR = Path(__file__).parent / "profiles"
if FROZEN and (PROJECT_ROOT / "autoplay/games/tos/profiles").is_dir():
    # The exe carries a copy, but profiles that were changed since it was built should count
    PROFILE_DIR = PROJECT_ROOT / "autoplay/games/tos/profiles"
