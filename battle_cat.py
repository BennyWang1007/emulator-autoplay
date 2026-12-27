

import os

import cv2
import numpy as np

import time
# from script_kit import ScriptTool
# from number_recognition import NumberRecognizer


print("battle_cat.py")

CAT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cat")

# Define slot coordinates (manually determined or through a grid detection algorithm)


CAT_POS_X0, CAT_POS_X1 = 350, 1080
CAT_POS_Y0, CAT_POS_Y1 = 632, 766
CAT_LEFTUP = [
    ((CAT_POS_X1 - CAT_POS_X0) * i // 4 + CAT_POS_X0, (CAT_POS_Y1 - CAT_POS_Y0) * j + CAT_POS_Y0)
    for j in range(2) for i in range(5)
]

slot_width: int = 160
slot_height: int = 122

CAT_SLOTS = [(x, y, slot_width, slot_height) for x, y in CAT_LEFTUP]
# print(slots)


# Digits sit in fixed-width cells, right-aligned in the cropped budget area
BUDGET_CELL_WIDTH = 41
BUDGET_THRESHOLD = 0.45


def load_budget_templates() -> dict[str, np.ndarray]:
    """Load the binarised glyph for each character that can appear in the budget."""
    names = {str(digit): str(digit) for digit in range(10)} | {"/": "slash"}
    templates = {}
    for char, name in names.items():
        template = cv2.imread(os.path.join(CAT_DIR, 'budget_text', f'{name}.png'), cv2.IMREAD_GRAYSCALE)
        assert template is not None, f"Budget glyph {name}.png not found"
        _, templates[char] = cv2.threshold(template, 127, 255, cv2.THRESH_BINARY)
    return templates


BUDGET_TEMPLATES = load_budget_templates()


def match_character(cell: np.ndarray, templates: dict[str, np.ndarray], threshold: float) -> str:
    """Return the character that looks most like the cell, or "" if none is close enough."""
    scores = {
        char: cv2.matchTemplate(cell, template, cv2.TM_CCOEFF_NORMED).max()
        for char, template in templates.items()
    }
    best = max(scores, key=scores.__getitem__)
    return best if scores[best] >= threshold else ""


def is_in_cooldown(image: np.ndarray) -> bool:
    """
    Check if the image is in cooldown based on specific color criteria.
    Assumes the image is a NumPy array in BGR format.
    (Images in cooldown should not be all aqua or black.)
    :param image: Input image as a NumPy array.
    :return: True if the image is in cooldown, False otherwise.
    """
    cooldown_image = image[86:106, 8:143]
    # cv2.imwrite(f'E:/{time.time()}.png', image)
    threshold = 10
    b, g, r = cv2.split(cooldown_image)
    is_aqua = (b > (255 - threshold)) & (g > (255 - threshold)) & (r < threshold)
    is_black = (b < threshold) & (g < threshold) & (r < threshold)

    return bool((is_aqua | is_black).all(axis=None))


def yellowness(image: np.ndarray) -> np.ndarray:
    """Grayscale image that is bright where the BGR image is yellow, like the price digits."""
    b, g, r = cv2.split(image.astype(np.int16))
    return np.clip(np.minimum(g, r) - b, 0, 255).astype(np.uint8)


SLOT_DIGIT_THRESHOLD = 0.55


def load_slot_templates() -> dict[str, np.ndarray]:
    templates = {}
    for digit in range(10):
        template = cv2.imread(os.path.join(CAT_DIR, 'slot_image', f'{digit}.png'))
        assert template is not None, f"Slot digit {digit}.png not found"
        templates[str(digit)] = yellowness(template)
    return templates


SLOT_VALUE_TEMPLATES = load_slot_templates()


def get_slot_value(slot_img: np.ndarray) -> int:
    """Read the price of a slot, or 0 if there is none."""
    price_img = yellowness(slot_img[86:122, 40:132])
    # Four 15x27 digits, 21 px apart. The slots are not perfectly aligned, so allow 1 px around each.
    cells = [price_img[4:33, 7 + 21 * i:24 + 21 * i] for i in range(4)]
    digits = "".join(match_character(cell, SLOT_VALUE_TEMPLATES, SLOT_DIGIT_THRESHOLD) for cell in cells)
    return int(digits) if digits else 0


def get_budgets(screen: np.ndarray) -> tuple[int, int]:
    """
    Extract budget value from the screen.
    Assumes the screen is a NumPy array in BGR format.
    :param screen: Input screen as a NumPy array.
    :return: A tuple containing the budget and max budget.
    """

    return read_budget(screen[14:72, 1106:1552])


def read_budget(budget_img: np.ndarray) -> tuple[int, int]:
    """Read (budget, max budget) from the budget area cropped out of the screen."""
    budget_img = budget_img[8:54, :]

    # check the yellow color
    hsv = cv2.cvtColor(budget_img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([20, 100, 100], dtype=np.uint8), np.array([30, 255, 255], dtype=np.uint8))

    text = ""
    for right in range(mask.shape[1], 0, -BUDGET_CELL_WIDTH):
        cell = mask[:, max(0, right - BUDGET_CELL_WIDTH):right]
        if cell.shape[1] < max(template.shape[1] for template in BUDGET_TEMPLATES.values()):
            break
        char = match_character(cell, BUDGET_TEMPLATES, BUDGET_THRESHOLD)
        if not char:
            break
        text = char + text

    budget, _, max_budget = text.partition("/")
    return int(budget or 0), int(max_budget.replace("/", "") or 0)


def get_slot_prices(screen: np.ndarray) -> list[int]:
    prices = []
    for x, y, w, h in CAT_SLOTS:
        slot_img = screen[y:y+h, x:x+w]
        if is_in_cooldown(slot_img):
            prices.append(0)
            continue
        price = get_slot_value(slot_img)
        price = price if price > 0 else 1
        prices.append(price)
    # Display the prices in a 2x5 grid format for debugging
    print("Slot prices:")
    for row in range(2):
        print(" ".join(f"{prices[row * 5 + col]:>4}" for col in range(5)))
    return prices


def get_playable_slots(screen: np.ndarray, budget=9999) -> list[int]:
    playable_slots = []
    prices = get_slot_prices(screen)
    print(f"Prices: {prices}")
    for idx, price in enumerate(prices):
        if price == 0:
            continue
        if price > budget:
            continue
        playable_slots.append(idx)
    return playable_slots


def main():
    # import time
    # # Load the image
    # # image = cv2.imread('battle_slot_cooling_down.png')
    # # image = cv2.imread('battle_money_full.png')
    # # image = cv2.imread('Screenshot_20240628-170549.png')
    # image = cv2.imread('cat/budget_text/Screenshot_20240628-171132.png')
    # print(f"Image shape: {image.shape}")

    image = cv2.imread(R"E:\battle_training.png")

    # script_tool = ScriptTool(scale_factor=1.0)
    # image = script_tool.screencap()

    start_time = time.time()
    while True:
        budget, max_budget = get_budgets(image)  # 0.42s / 100 loops
        print(f"Budget: {budget}, Max budget: {max_budget}")

        playable_slots = get_playable_slots(image, budget)  # 7.4s / 100 loops
        print(f"Playable slots: {playable_slots}")
        # time.sleep(1.0)  # Sleep to avoid too frequent screencaps
        break

    print(f"Time: {time.time() - start_time:.2f}s")

    # for idx, (x, y, w, h) in enumerate(slots):
    #     slot_img = image[y:y+h, x:x+w]
    #     cooldown = is_in_cooldown(slot_img)
    #     value = get_currency_value(slot_img)
    #     affordable = value <= budget
    #     playable = not cooldown and value != 0 and affordable
    #     print(f"Slot {idx + 1}: {cooldown=}, {playable=}, {value=}")

    # budget, max_budget = get_budgets(image)
    # print(f"Budget: {budget}, Max budget: {max_budget}")


if __name__ == '__main__':
    main()
