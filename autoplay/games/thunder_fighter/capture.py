"""Capture screenshots and crop template images for Thunder Fighter auto-farm.

Usage:
    python -m autoplay.games.thunder_fighter.capture screenshot
    python -m autoplay.games.thunder_fighter.capture crop <screenshot> <x> <y> <w> <h> <name>

    python -m autoplay.games.thunder_fighter.capture title <stage>     # while the window of the stage is open
    python -m autoplay.games.thunder_fighter.capture stars             # while the map shows the new stages

To add a stage: "stars" prints where the stages on the screen are; put the new ones in assets/stages/stages.toml.
Then open each one and save its title.

The first command saves a full screenshot with a grid overlay so you can read coordinates.
The second crops a region and saves it as an asset template.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

from autoplay.core.device import DeviceShell, choose_adb_device
from autoplay.core.logger import Logger
from autoplay.core.templates import read_image
from autoplay.games.thunder_fighter import ASSET_DIR
from autoplay.games.thunder_fighter.stage_map import (
    STAGE_DIR, TITLE_SIZE, TITLE_TOPS, TITLE_X, TOLERANCE, find_scroll, find_stars, load_positions,
)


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


def save_title(stage: int) -> None:
    image = DeviceShell(choose_adb_device().serial, Logger("capture")).screencap()
    start = read_image(ASSET_DIR / "start.png")
    scores = cv2.matchTemplate(image[:, 340:560], start, cv2.TM_CCOEFF_NORMED)
    _, score, _, (_, y) = cv2.minMaxLoc(scores)
    if score < 0.9:
        raise SystemExit("Open the window of the stage first")
    top = TITLE_TOPS["start" if y < 1060 else "start_boss"]
    out = STAGE_DIR / f"title_{stage:02d}.png"
    cv2.imwrite(str(out), image[top:top + TITLE_SIZE[1], TITLE_X:TITLE_X + TITLE_SIZE[0]])
    print(f"Saved {out}")


def show_stars() -> None:
    image = DeviceShell(choose_adb_device().serial, Logger("capture")).screencap()
    found = find_stars(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY),
                       cv2.cvtColor(read_image(ASSET_DIR / "stars.png"), cv2.COLOR_BGR2GRAY), 1)
    positions = load_positions()
    scroll = find_scroll(found, positions)
    if scroll is None:
        raise SystemExit("At least half of the stages on the screen, and two, must be known already")
    for x, y in sorted(found, key=lambda star: -star[1]):
        stage = next((stage for stage, (known_x, height) in positions.items()
                      if abs(x - known_x) <= TOLERANCE and abs(scroll - height - y) <= TOLERANCE), "new")
        print(f"{stage} = [{x}, {scroll - y}]")


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0] == "screenshot":
        screenshot()
    elif args[0] == "crop" and len(args) == 7:
        crop(args[1], int(args[2]), int(args[3]), int(args[4]), int(args[5]), args[6])
    elif args[0] == "title" and len(args) == 2:
        save_title(int(args[1]))
    elif args == ["stars"]:
        show_stars()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
