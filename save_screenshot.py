"""Save a screenshot of the connected device to screenshot_dir (see config.example.toml)."""
from datetime import datetime

from autoplay.config import config
from autoplay.core.script_tool import ScriptTool


def main() -> None:
    path = config.screenshot_dir / f"screenshot_{datetime.now():%Y-%m-%d_%H-%M-%S}.png"
    ScriptTool().screencap(save=True, path=str(path))
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
