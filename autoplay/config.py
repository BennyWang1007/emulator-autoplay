"""Machine-specific settings, read from ``config.local.toml`` when it exists.

Relative paths start from the project folder.
"""
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

# The exe unpacks itself somewhere else, but it belongs in the project folder, next to the card images
FROZEN = bool(getattr(sys, "frozen", False))
PROJECT_ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent.parent
LOCAL_CONFIG = PROJECT_ROOT / "config.local.toml"


@dataclass(frozen=True)
class Config:
    # Card images exported from Tower of Saviors
    tos_card_dir: Path = PROJECT_ROOT / "tos_assets/export/Texture2D"
    # Tower of Saviors bundles copied from the emulator
    tos_bundle_dir: Path = PROJECT_ROOT / "tos_assets/bundlev2"
    # Where screenshots taken by the scripts are saved
    screenshot_dir: Path = PROJECT_ROOT / "screenshots"
    # Where the page saves how each run went
    run_dir: Path = PROJECT_ROOT / "output/runs"


def load_config(path: Path = LOCAL_CONFIG) -> Config:
    if not path.exists():
        return Config()
    with path.open("rb") as f:
        values = tomllib.load(f)
    unknown = values.keys() - Config.__dataclass_fields__.keys()
    if unknown:
        raise ValueError(f"Unknown settings in {path}: {', '.join(sorted(unknown))}")
    return Config(**{key: PROJECT_ROOT / value for key, value in values.items()})


config = load_config()
