"""Cover private parts of the Tower of Saviors screenshots with one solid colour. See README.md.

    python tools/censor/censor.py            write covered images and previews to output/censor
    python tools/censor/censor.py --apply    also replace the ones in tests/fixtures/tos that changed

The originals stay in screenshots/originals/tos, outside git. No mosaic or blur: the pixels are replaced.
"""
import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ORIGINALS = ROOT / "screenshots/originals/tos"
FIXTURES = ROOT / "tests/fixtures/tos"
OUTPUT = ROOT / "output/censor"
# Names of players to look for, one per line. They are private too, so the file is not in git
NAMES = ROOT / "screenshots/originals/names.txt"
PRIVATE_TEXT = (r"uid", r"\d{1,3}(?:[,.]\d{3}){2,}", r"20\d\d-\d\d-\d\d")      # coins, dates

COLOR = (120, 60, 90)
WIDTH, HEIGHT = 900, 1600

# The smallest PNG without losing anything: about a quarter smaller than the default of OpenCV
SAVE_OPTIONS = {
    ".png": [cv2.IMWRITE_PNG_COMPRESSION, 9, cv2.IMWRITE_PNG_FILTER, cv2.IMWRITE_PNG_FILTER_NONE],
    ".jpg": [cv2.IMWRITE_JPEG_QUALITY, 97],
}

# Tag: what it covers, as (left, top, right, bottom) on a 900x1600 screenshot
RULES = {
    # Name, level, experience, avatar, coins and stones at the top; also when they are blurred behind a window
    "profile": [(0, 0, 900, 188), (360, 0, 540, 232)],
    # Stamina on the button at the bottom
    "stamina": [(365, 1378, 540, 1444)],
    # Loot and coins at the top left of a battle
    "battle": [(0, 82, 288, 140)],
    # Before a battle: the name of the team, and the row to choose another one. The layout moved over the years
    "team": [(85, 318, 260, 360), (0, 636, 900, 728)],
    "team_2026_09": [(85, 348, 260, 386), (0, 664, 900, 757)],
    "team_2025": [(85, 363, 260, 400), (0, 677, 900, 770)],
    # The co-leader list: everything except the cards
    "friend_list": [(205, 140, 900, 1432)],
    # One co-leader: name, UID, level and title
    "friend": [(80, 745, 825, 928)],
    # Names of players in raids
    "raid_home": [(20, 500, 880, 990), (228, 1040, 370, 1085)],         # also the numbers of finished raids
    "raid_prepare": [(118, 1442, 216, 1488)],
    "raid_rewards": [box for y in range(376, 1257, 176) for box in ((228, y, 398, y + 48), (236, y + 64, 350, y + 104))]
                    + [(228, 1408, 365, 1450)],     # the next name, cut off by the menu
    "raid_log_ready": [(100, 495, 800, 550), (100, 590, 800, 935)],
    "raid_log_waiting": [(100, 450, 800, 508), (100, 545, 800, 895)],
    # How many days the player has logged in
    "login_days": [(320, 758, 396, 804)],
    # When levels open. Not private, but the check for dates cannot tell
    "opening_dates": [(225, 1070, 570, 1120), (225, 1246, 570, 1296), (225, 1420, 330, 1470)],
    # How many magic stones are left, in the window that offers to revive the team
    "stones": [(228, 772, 294, 814)],
    # Who created the raid, on the result
    "raid_creator": [(600, 734, 745, 776)],
    # How full the bag is
    "bag": [(330, 645, 570, 715)],
    # Not enough stamina: this window reaches the top, and shows how many stones and potions are left
    "stock": [(0, 0, 900, 85), (0, 85, 50, 188), (850, 85, 900, 188), (560, 252, 775, 297), (270, 1262, 768, 1300)]
             + [(270, y, 768, y + 60) for y in range(380, 1116, 147)],
}

IMAGES = {
    # Battles
    "battle_terry_double_skills.png": ["battle"],
    "battle_chrono_hidden_runes.png": ["battle"],
    "battle_terry_emilia.png": ["battle"],
    "skill_menu_tall.png": ["battle"],
    "battle_moriarty_chrono.png": ["battle"],
    "skill_menu.png": ["battle"],
    "skill_element_circle.png": ["battle"],
    "skill_tap_runes.png": ["battle"],
    "skill_menu_combo_odin.png": ["battle"],
    "skill_menu_combo_dihong.png": ["battle"],
    "skill_menu_combo_xuanyuan.png": ["battle"],
    "battle_moriarty.png": ["battle"],
    "raid_slifer_ready.png": ["battle"],
    "raid_slifer_toggle_on.png": ["battle"],
    "raid_skills_locked.png": ["battle"],
    "raid_skills_locked_no_badge.jpg": ["battle"],
    "unlock_before.jpg": ["battle"],
    "unlock_after.jpg": ["battle"],
    "move_before.jpg": ["battle"],
    "move_after.jpg": ["battle"],
    "battle_end.png": ["profile"],                  # the result
    # Before a battle
    "prepare_no_coleader_2024.png": ["profile", "team_2025"],
    "prepare_moriarty.png": ["profile", "team_2025"],
    "prepare_no_coleader.png": ["profile", "team_2026_09"],
    "prepare_terry.png": ["profile", "team_2026_09"],
    "confirm_to_battle.png": ["profile", "team"],
    "raid_prepare_slifer.png": ["profile", "team"],
    "raid_prepare_slifer_keith.png": ["profile", "team", "raid_prepare"],
    "raid_prepare_wrong_team.png": ["profile", "team"],
    "no_stamina.png": ["stock"],
    # Choosing a co-leader
    "coleader_list_terry.png": ["friend_list"],
    "coleader_list_filtered.png": ["friend_list"],
    "coleader_list_unfiltered.png": ["friend_list"],
    "confirm_coleader.png": ["friend"],
    "coleader_filter.png": [],
    "coleader_filter_dark_dragon.png": [],
    # Raids
    "raid_home.png": ["profile", "stamina", "raid_home"],
    "raid_home_unfinished.png": ["profile", "stamina", "raid_home"],
    "raid_create.png": ["profile", "stamina"],
    "raid_create_older_event.png": ["profile", "stamina"],
    "raid_rewards_empty.png": ["profile", "stamina"],
    "raid_rewards_list.png": ["profile", "stamina", "raid_rewards"],
    # Windows that may appear at any time
    "connection_lost.png": ["profile"],
    "download_failed.png": ["profile"],
    "unfinished_battle.png": [],
    "game_over_no_revive.png": ["battle"],
    "game_over_can_revive.png": ["battle", "stones"],
    "game_over_leave.png": ["battle"],
    "game_over_raid.png": ["battle"],
    "raid_defeated.png": ["profile", "raid_creator"],
    # From the main screen to the raids
    "route_home.png": ["profile", "stamina"],
    "route_home_event.png": ["profile", "stamina"],
    "route_ruins.png": ["profile", "stamina", "opening_dates"],
    "route_events.png": ["profile", "stamina"],
    # The first login of a day
    "login_new_information.png": ["profile"],
    "login_event_notice.png": [],
    "login_event_list.png": [],
    "login_reward.png": ["login_days"],
    "login_monthly_pack.png": [],
    "login_sign_in_reward.png": [],
    "login_bonus_stage.png": ["profile", "stamina"],
    # Raids, with a window in front of a blurred screen
    "raid_bag_full.png": ["profile", "bag"],
    "raid_rewards_full.png": ["profile"],
    "raid_rewards_received.png": ["profile"],
    "raid_spirit_recovered.png": ["profile"],
    "raid_unfinished_ready.png": ["profile", "raid_log_ready"],
    "raid_unfinished_waiting.jpg": ["profile", "raid_log_waiting"],
}


def boxes_of(name: str) -> list[tuple[int, int, int, int]]:
    return [box for tag in IMAGES[name] for box in RULES[tag]]


def is_covered(name: str, image: np.ndarray) -> bool:
    """Whether everything the tags ask for is one solid colour; JPEG changes colours a little."""
    return all(np.abs(image[top + 8:bottom - 8, left + 8:right - 8].astype(int) - COLOR).max() <= 12
               for left, top, right, bottom in boxes_of(name))


def write_preview(path: Path, image: np.ndarray, tags: list[str]) -> None:
    for row, tag in enumerate(tags or ["(no tags)"]):
        (width, _), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 1, 2)
        cv2.rectangle(image, (WIDTH - width - 16, row * 42), (WIDTH, row * 42 + 42), (0, 0, 0), -1)
        cv2.putText(image, tag, (WIDTH - width - 8, row * 42 + 31), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
    cv2.imwrite(str(path), image)


def cover_all() -> None:
    names = {path.name for path in ORIGINALS.iterdir()}
    if names != IMAGES.keys():
        raise SystemExit(f"Without tags in IMAGES: {sorted(names - IMAGES.keys())}\n"
                         f"Without an original: {sorted(IMAGES.keys() - names)}")
    shutil.rmtree(OUTPUT, ignore_errors=True)
    for folder in ("images", "preview"):
        (OUTPUT / folder).mkdir(parents=True)
    for name, tags in IMAGES.items():
        image = cv2.imread(str(ORIGINALS / name))
        assert image is not None and image.shape == (HEIGHT, WIDTH, 3), f"{name} is not a 900x1600 image"
        for left, top, right, bottom in boxes_of(name):
            image[top:bottom, left:right] = COLOR
        cv2.imwrite(str(OUTPUT / "images" / name), image, SAVE_OPTIONS[Path(name).suffix])
        write_preview(OUTPUT / "preview" / name, image, tags)


def find_private_text(folder: Path) -> list[str]:
    """Read the images with the OCR of Windows. Enlarged twice, because it misses small text otherwise."""
    names = NAMES.read_text(encoding="utf-8").split("\n") if NAMES.is_file() else []
    patterns = [re.escape(name.strip().lower()) for name in names if name.strip()] + list(PRIVATE_TEXT)
    with tempfile.TemporaryDirectory() as temporary:
        enlarged, report = Path(temporary) / "images", Path(temporary) / "report.txt"
        enlarged.mkdir()
        for path in folder.iterdir():
            image = cv2.imread(str(path))
            assert image is not None, f"Cannot read {path}"
            image = cv2.resize(image, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
            cv2.imwrite(str(enlarged / f"{path.name}.bmp"), image)
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(Path(__file__).with_name("ocr.ps1")), str(enlarged), str(report)], check=True)
        lines = [line.split("\t") for line in report.read_text(encoding="utf-8-sig").splitlines()]
    return sorted({f"{name.removesuffix('.bmp')}: {match.group()}" for name, _, text in lines for pattern in patterns
                   for match in re.finditer(pattern, text.replace(" ", "").lower())})


def replace_changed(source: Path, target: Path) -> list[str]:
    """Copy the images that look different. The others stay as they are: git keeps every version of a file."""
    changed = []
    for path in sorted(source.iterdir()):
        new, old = cv2.imread(str(path)), None
        if (target / path.name).is_file():
            old = cv2.imread(str(target / path.name))
        assert new is not None, f"Cannot read {path}"
        if old is None or not np.array_equal(old, new):
            shutil.copy(path, target / path.name)
            changed.append(path.name)
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description="Cover private parts of the test screenshots.")
    parser.add_argument("--apply", action="store_true", help="replace the images in tests/fixtures/tos that changed")
    apply = parser.parse_args().apply
    cover_all()
    print(f"Wrote {len(IMAGES)} images. Look at {OUTPUT / 'preview'}")
    if not NAMES.is_file():
        print(f"No {NAMES}, so names are not looked for")
    if found := find_private_text(OUTPUT / "images"):
        raise SystemExit("Private text is still readable:\n" + "\n".join(found))
    print("No private text found")
    if apply:
        changed = replace_changed(OUTPUT / "images", FIXTURES)
        print(f"Replaced {len(changed)} images in {FIXTURES}" + "".join(f"\n  {name}" for name in changed))


if __name__ == "__main__":
    main()
