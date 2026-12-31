"""Capture screenshots and crop template images for Thunder Fighter auto-farm.

Usage:
    python -m autoplay.games.thunder_fighter.capture screenshot
    python -m autoplay.games.thunder_fighter.capture crop <screenshot> <x> <y> <w> <h> <name>

The first command saves a full screenshot with a grid overlay so you can read coordinates.
The second crops a region and saves it as an asset template.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

from autoplay.core.device import DeviceShell, choose_adb_device
from autoplay.core.logger import Logger
from autoplay.games.thunder_fighter import ASSET_DIR


def screenshot(out_dir: Path | None = None) -> None:
    device = choose_adb_device()
    shell = DeviceShell(device.serial, Logger("capture"))
    image = shell.screencap()
    h, w = image.shape[:2]
    print(f"Screen: {w}x{h}")

    overlay = image.copy()
    for x in range(0, w, 100):
        cv2.line(overlay, (x, 0), (x, h), (0, 255, 0), 1)
        cv2.putText(overlay, str(x), (x + 2, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
    for y in range(0, h, 100):
        cv2.line(overlay, (0, y), (w, y), (0, 255, 0), 1)
        cv2.putText(overlay, str(y), (2, y + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)

    dest = out_dir or ASSET_DIR
    dest.mkdir(parents=True, exist_ok=True)
    raw_path = dest / "screenshot_raw.png"
    grid_path = dest / "screenshot_grid.png"
    cv2.imwrite(str(raw_path), image)
    cv2.imwrite(str(grid_path), overlay)
    print(f"Raw:  {raw_path}")
    print(f"Grid: {grid_path}")


def crop(screenshot_path: str, x: int, y: int, w: int, h: int, name: str) -> None:
    image = cv2.imdecode(np.fromfile(screenshot_path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise SystemExit(f"Cannot read {screenshot_path}")
    region = image[y:y + h, x:x + w]
    out = ASSET_DIR / f"{name}.png"
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), region)
    print(f"Saved {out}  ({w}x{h} from ({x},{y}))")


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0] == "screenshot":
        screenshot()
    elif args[0] == "crop" and len(args) == 7:
        crop(args[1], int(args[2]), int(args[3]), int(args[4]), int(args[5]), args[6])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
