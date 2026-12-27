"""
Candy Crush grid detection and move finding module.
Provides functions for detecting candies on screen, converting to grid,
and finding possible moves.
"""

import os

import cv2
import numpy as np
from cv2.typing import MatLike


# Grid interval (x, y) - includes template size
GRID_INTERVAL_X = 96
GRID_INTERVAL_Y = 104


class CandyCrushCandyTemplate:
    def __init__(self, template_path: str, masked: bool, size: tuple[int, int], candy_type: str, candy_name: str):
        self.template_path = template_path
        self.masked = masked
        self.size = size
        self.candy_type = candy_type
        self.candy_name = candy_name
        self.template_image = cv2.imread(template_path, cv2.IMREAD_UNCHANGED)
        # Also create grayscale version for matching
        if self.template_image is not None:
            if len(self.template_image.shape) == 3:
                self.template_gray = cv2.cvtColor(self.template_image[:, :, :3], cv2.COLOR_BGR2GRAY)
            else:
                self.template_gray = self.template_image


# Load candy templates
CANDY_MATERIAL_DIR = os.path.join(os.path.dirname(__file__),
                                  "candy_crush_material", "candy")
candy_templates: dict[str, CandyCrushCandyTemplate] = {}

for file in os.listdir(CANDY_MATERIAL_DIR):
    if file.endswith(".png"):
        # Filename format: "type_name_masked_WxH.png"
        name_part = file[:-4]  # Remove .png
        parts = name_part.split("_")
        if len(parts) >= 4:
            candy_type = parts[0]  # e.g., "normal", "enhenced", "special"
            candy_name = parts[1]  # e.g., "red", "green", "wildcard"
            mask_part = parts[2]   # e.g., "masked", "unmasked"
            size_part = parts[3]   # e.g., "64x64"
            width, height = map(int, size_part.split("x"))
            key = f"{candy_type}_{candy_name}"
            candy_templates[key] = CandyCrushCandyTemplate(
                template_path=os.path.join(CANDY_MATERIAL_DIR, file),
                masked=mask_part == "masked",
                size=(width, height),
                candy_type=candy_type,
                candy_name=candy_name
            )


def find_all_template_matches(
    image: MatLike,
    template: MatLike,
    threshold: float = 0.8
) -> list[tuple[int, int]]:
    """
    Find all positions where the template matches in the image.
    Returns list of (x, y) center positions.
    """
    if len(image.shape) == 3:
        image_gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        image_gray = image

    if len(template.shape) == 3:
        template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
    else:
        template_gray = template

    result = cv2.matchTemplate(image_gray, template_gray, cv2.TM_CCOEFF_NORMED)
    locations = np.where(result >= threshold)

    h, w = template_gray.shape[:2]

    # Get all match positions (center coordinates)
    positions = []
    for pt in zip(*locations[::-1]):  # [::-1] to get (x, y) instead of (y, x)
        center_x = pt[0] + w // 2
        center_y = pt[1] + h // 2
        positions.append((center_x, center_y))

    # Apply non-maximum suppression to avoid duplicate detections
    if len(positions) > 0:
        positions = _non_max_suppression(positions, w // 2)

    return positions


def find_all_template_matches2(
    image: MatLike,
    template: MatLike,
    mask: MatLike | None = None,
    threshold: float = 0.8
) -> list[tuple[int, int]]:
    """
    Find all positions where the template matches in the image using RGB channels.
    Returns list of (x, y) center positions.
    """

    if mask is None:
        return find_all_template_matches(image, template, threshold)

    # Use RGB images directly for matching all channels
    image_rgb = image if len(image.shape) == 3 else cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    template_rgb = template if len(template.shape) == 3 else cv2.cvtColor(template, cv2.COLOR_GRAY2BGR)

    if len(mask.shape) == 3:
        mask_gray = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
    else:
        mask_gray = mask
    result = cv2.matchTemplate(image_rgb, template_rgb, cv2.TM_CCOEFF_NORMED, mask=mask_gray)

    locations = np.where(result >= threshold)

    h, w = template_rgb.shape[:2]

    # Get all match positions (center coordinates)
    positions = []
    for pt in zip(*locations[::-1]):  # [::-1] to get (x, y) instead of (y, x)
        center_x = pt[0] + w // 2
        center_y = pt[1] + h // 2
        positions.append((center_x, center_y))

    # Apply non-maximum suppression to avoid duplicate detections
    if len(positions) > 0:
        positions = _non_max_suppression(positions, w // 2)

    return positions


def _non_max_suppression(positions: list[tuple[int, int]], min_distance: int) -> list[tuple[int, int]]:
    """Remove duplicate detections that are too close to each other."""
    if len(positions) == 0:
        return positions

    positions = sorted(positions, key=lambda p: (p[0], p[1]))

    filtered: list[tuple[int, int]] = []
    for pos in positions:
        is_duplicate = False
        for existing in filtered:
            dist = ((pos[0] - existing[0]) ** 2 + (pos[1] - existing[1]) ** 2) ** 0.5
            if dist < min_distance:
                is_duplicate = True
                break
        if not is_duplicate:
            filtered.append(pos)

    return filtered


def read_screen_and_find_candies(screen_image: MatLike, use_mask: bool, threshold: float = 0.8) -> list[tuple[str, tuple[int, int]]]:
    """
    Find all candies in the screen image using template matching.
    Returns list of (candy_key, (x, y)) where candy_key is "type_name" and (x, y) is center position.
    Prioritizes enhanced versions over normal versions when both match at the same position.
    """
    found_candies = []

    for candy_key, candy_template in candy_templates.items():
        if candy_template.template_image is None:
            continue

        # positions = find_all_template_matches(
        positions = find_all_template_matches2(
            screen_image,
            candy_template.template_image[:, :, :3],  # Use BGR channels only
            mask=candy_template.template_image[:, :, 3] if candy_template.masked and use_mask else None,  # Use alpha channel as mask if masked
            threshold=threshold
        )

        for pos in positions:
            found_candies.append((candy_key, pos))

    # Remove duplicates: prefer enhanced over normal at same position
    found_candies = _deduplicate_candies(found_candies)

    return found_candies


def _deduplicate_candies(
    found_candies: list[tuple[str, tuple[int, int]]],
    min_distance: int = 40
) -> list[tuple[str, tuple[int, int]]]:
    """
    Remove duplicate candies at same position.
    Prefers enhanced over normal versions.
    """
    if len(found_candies) == 0:
        return found_candies

    def sort_key(item):
        candy_key, pos = item
        priority = 0 if candy_key.startswith("enhanced") else 1
        return (pos[1], pos[0], priority)

    sorted_candies = sorted(found_candies, key=sort_key)

    filtered: list[tuple[str, tuple[int, int]]] = []
    for candy_key, pos in sorted_candies:
        is_duplicate = False
        for existing_key, existing_pos in filtered:
            dist = ((pos[0] - existing_pos[0]) ** 2 + (pos[1] - existing_pos[1]) ** 2) ** 0.5
            if dist < min_distance:
                candy_color = candy_key.split("_")[1]
                existing_color = existing_key.split("_")[1]
                if candy_color == existing_color:
                    is_duplicate = True
                    break
        if not is_duplicate:
            filtered.append((candy_key, pos))

    return filtered


def gridify_candies(
    found_candies: list[tuple[str, tuple[int, int]]],
    grid_interval: tuple[int, int] = (GRID_INTERVAL_X, GRID_INTERVAL_Y),
    grid_origin: tuple[int, int] | None = None
) -> tuple[dict[tuple[int, int], str], tuple[int, int], tuple[int, int], dict[tuple[int, int], tuple[int, int]]]:
    """
    Convert found candy positions to grid coordinates.

    Args:
        found_candies: List of (candy_key, (x, y)) tuples
        grid_interval: (dx, dy) spacing between grid cells
        grid_origin: (x, y) origin of grid, if None, will be calculated from min positions

    Returns:
        grid_dict: Dictionary mapping (row, col) to candy_key
        grid_size: (rows, cols) size of the grid
        grid_origin: (x, y) origin used for the grid
        grid_positions: Dictionary mapping (row, col) to (x, y) screen positions
    """
    if len(found_candies) == 0:
        return {}, (0, 0), (0, 0), {}

    if grid_origin is None:
        min_x = min(pos[0] for _, pos in found_candies)
        min_y = min(pos[1] for _, pos in found_candies)
        grid_origin = (min_x, min_y)

    dx, dy = grid_interval
    origin_x, origin_y = grid_origin

    grid_dict = {}
    grid_positions = {}
    max_row, max_col = 0, 0

    for candy_key, (x, y) in found_candies:
        col = round((x - origin_x) / dx)
        row = round((y - origin_y) / dy)

        if col < 0 or row < 0:
            continue

        grid_dict[(row, col)] = candy_key
        max_row = max(max_row, row)
        max_col = max(max_col, col)
        grid_positions[(row, col)] = (x, y)

    return grid_dict, (max_row + 1, max_col + 1), grid_origin, grid_positions


def get_candy_symbol(candy_key: str) -> str:
    """Get a short symbol for displaying in grid."""
    symbol_map = {
        # "normal_red": "R ",
        # "normal_green": "G ",
        # "normal_blue": "B ",
        # "normal_orange": "O ",
        # "normal_purple": "P ",
        # "normal_yellow": "Y ",
        # "enhanced_red": "R*",
        # "enhanced_green": "G*",
        # "enhanced_blue": "B*",
        # "enhanced_orange": "O*",
        # "enhanced_purple": "P*",
        # "enhanced_yellow": "Y*",
        # "fish_red": "R~",
        # "fish_green": "G~",
        # "fish_blue": "B~",
        # "fish_orange": "O~",
        # "fish_purple": "P~",
        # "fish_yellow": "Y~",
        # "wrapped_red": "R#",
        # "wrapped_green": "G#",
        # "wrapped_blue": "B#",
        # "wrapped_orange": "O#",
        # "wrapped_purple": "P#",
        # "wrapped_yellow": "Y#",
        "colorbomb_wildcard": "C*",
    }
    for color in ["red", "green", "blue", "orange", "purple", "yellow"]:
        symbol_map[f"normal_{color}"] = color[0].upper() + " "
        symbol_map[f"enhanced_{color}"] = color[0].upper() + "*"
        symbol_map[f"enhanced2_{color}"] = color[0].upper() + "*"
        symbol_map[f"fish_{color}"] = color[0].upper() + "~"
        symbol_map[f"wrapped_{color}"] = color[0].upper() + "#"
        symbol_map[f"mysterious_{color}"] = color[0].upper() + "?"
        symbol_map[f"key_{color}"] = color[0].upper() + "K"

    # print(f"candy_key: {candy_key}, symbol: {symbol_map.get(candy_key, '? ')}")

    return symbol_map.get(candy_key, "? ")


def print_grid(grid_dict: dict[tuple[int, int], str], grid_size: tuple[int, int]) -> str:
    """Print the candy grid as text."""
    rows, cols = grid_size
    lines = []

    header = "   " + " ".join(f"{i:2}" for i in range(cols))
    lines.append(header)
    lines.append("   " + "-" * (cols * 3))

    for row in range(rows):
        row_str = f"{row:2}|"
        for col in range(cols):
            if (row, col) in grid_dict:
                symbol = get_candy_symbol(grid_dict[(row, col)])
            else:
                symbol = ". "
            row_str += symbol + " "
        lines.append(row_str)

    result = "\n".join(lines)
    print(result)
    return result


def find_possible_moves(grid_dict: dict[tuple[int, int], str], grid_size: tuple[int, int]) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """
    Find possible moves that would create a match of 3 or more candies.
    Returns list of moves, where each move is ((row1, col1), (row2, col2)).

    Special rules:
    - Swapping 2 connected enhanced candies creates a match
    - Swapping a wildcard with any candy creates a match
    """
    rows, cols = grid_size
    moves = []

    def get_candy_color(candy_key: str) -> str:
        if candy_key:
            parts = candy_key.split("_")
            if len(parts) >= 2:
                return parts[1]
        return ""

    def is_enhanced(candy_key: str) -> bool:
        return candy_key.startswith("enhanced")

    def is_wildcard(candy_key: str) -> bool:
        return "wildcard" in candy_key.lower()

    def simulate_swap(pos1: tuple[int, int], pos2: tuple[int, int]) -> dict[tuple[int, int], str]:
        new_grid = grid_dict.copy()
        candy1 = grid_dict.get(pos1)
        candy2 = grid_dict.get(pos2)
        if candy1:
            new_grid[pos2] = candy1
        elif pos2 in new_grid:
            del new_grid[pos2]
        if candy2:
            new_grid[pos1] = candy2
        elif pos1 in new_grid:
            del new_grid[pos1]
        return new_grid

    def check_match_at(grid: dict[tuple[int, int], str], pos: tuple[int, int]) -> bool:
        row, col = pos
        candy_key = grid.get(pos)
        if not candy_key:
            return False

        color = get_candy_color(candy_key)
        if not color or color == "wildcard":
            return False

        # Check horizontal match
        h_count = 1
        for c in range(col - 1, -1, -1):
            if get_candy_color(grid.get((row, c), "")) == color:
                h_count += 1
            else:
                break
        for c in range(col + 1, cols):
            if get_candy_color(grid.get((row, c), "")) == color:
                h_count += 1
            else:
                break

        if h_count >= 3:
            # print(f"Checking match at {pos}: color={color}, h_count={h_count}")
            return True

        # Check vertical match
        v_count = 1
        for r in range(row - 1, -1, -1):
            if get_candy_color(grid.get((r, col), "")) == color:
                v_count += 1
            else:
                break
        for r in range(row + 1, rows):
            if get_candy_color(grid.get((r, col), "")) == color:
                v_count += 1
            else:
                break

        # if v_count >= 3:
        #     print(f"Checking match at {pos}: color={color}, v_count={v_count}")

        return v_count >= 3

    def is_valid_move(pos1: tuple[int, int], pos2: tuple[int, int]) -> bool:
        candy1 = grid_dict.get(pos1)
        candy2 = grid_dict.get(pos2)

        if not candy1 or not candy2:
            return False

        if is_enhanced(candy1) and is_enhanced(candy2):
            return True

        if is_wildcard(candy1) or is_wildcard(candy2):
            return True

        swapped_grid = simulate_swap(pos1, pos2)
        return check_match_at(swapped_grid, pos1) or check_match_at(swapped_grid, pos2)

    checked = set()
    for row in range(rows):
        for col in range(cols):
            pos = (row, col)
            if pos not in grid_dict:
                continue

            right = (row, col + 1)
            if right in grid_dict and (pos, right) not in checked and (right, pos) not in checked:
                if is_valid_move(pos, right):
                    moves.append((pos, right))
                checked.add((pos, right))

            bottom = (row + 1, col)
            if bottom in grid_dict and (pos, bottom) not in checked and (bottom, pos) not in checked:
                if is_valid_move(pos, bottom):
                    moves.append((pos, bottom))
                checked.add((pos, bottom))

    return moves


def get_move_screen_positions(
    moves: list[tuple[tuple[int, int], tuple[int, int]]],
    grid_positions: dict[tuple[int, int], tuple[int, int]]
) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    """
    Convert grid-based moves to screen positions.

    Returns list of ((x1, y1), (x2, y2)) screen positions for each move.
    """
    screen_moves = []
    for pos1, pos2 in moves:
        screen_pos1 = grid_positions.get(pos1)
        screen_pos2 = grid_positions.get(pos2)
        if screen_pos1 and screen_pos2:
            screen_moves.append((screen_pos1, screen_pos2))
    return screen_moves


# Alias for backward compatibility
get_possible_moves = find_possible_moves
