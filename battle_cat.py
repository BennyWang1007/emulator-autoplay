

import os

import cv2
import ddddocr
import numpy as np
# import pytesseract
from PIL import Image

import time
# from script_kit import ScriptTool
# from number_recognition import NumberRecognizer


print("battle_cat.py")

ocr = ddddocr.DdddOcr(show_ad=False)
ocr.set_ranges("0123456789/元")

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


budget_num_priority = "/8069245371"


def load_budget_templates():
    """Load and preprocess templates once."""
    names = ['slash', '8', '0', '6', '9', '2', '4', '5', '3', '7', '1']
    templates = []

    for name in names:
        template = cv2.imread(f'cat/budget_text/{name}.png', cv2.IMREAD_GRAYSCALE)
        # Apply threshold directly - no need for separate mask
        _, binary_template = cv2.threshold(template, 127, 255, cv2.THRESH_BINARY)
        templates.append(binary_template)

    return templates


budget_text_templates = load_budget_templates()
idx_to_char = {i: char for i, char in enumerate(budget_num_priority)}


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


SLOT_VALUE_TEMPLATES = {
    # i: (cv2.imread(f'cat/slot_image/{str(i)}.png', cv2.IMREAD_GRAYSCALE) if os.path.exists(f'cat/slot_image/{str(i)}.png') else None)
    i: (cv2.imread(f'cat/slot_image/{str(i)}.png', cv2.IMREAD_COLOR_BGR) if os.path.exists(f'cat/slot_image/{str(i)}.png') else None)
    for i in range(10)
}


def get_slot_value_single_number(slot_img, idx):
    num_img = slot_img[5:32, 8 + 21 * idx:8 + 21 * idx + 15]
    # show the processed image
    # cv2.imshow('num_img', num_img)
    # cv2.waitKey(0)

    # print(f"Slot {idx} number image shape: {num_img.shape}")
    # for i, template in SLOT_VALUE_TEMPLATES.items():
    #     print(f"Template {i} shape: {template.shape}" if template is not None else f"Template {i} is None")

    sim = [cv2.matchTemplate(num_img, template, cv2.TM_CCOEFF_NORMED)[0][0] if template is not None else 0 for i, template in SLOT_VALUE_TEMPLATES.items()]

    # print(f"Similarity scores: {sim}")
    # print("Sim scores: [", end=' ')
    # for s in sim:
    #     print(f"{s:.2f}", end=' ')
    # print("]")

    # amplyfying the similarity difference:
    sim = [s ** 0.5 for s in sim]
    # print("Amplified scores: [", end=' ')
    # for s in sim:
    #     print(f"{s:.2f}", end=' ')
    # print("]")

    best_match = max(enumerate(sim), key=lambda x: x[1])
    # print(f"Best match: {best_match}")
    if best_match[1] < 0.8:
        return "0"
    return str(best_match[0])


# Function to extract and read currency value
def get_slot_value(slot_img):
    # Preprocess for better OCR results
    # currency_pos = (40, 86, 92, 36)
    slot_img = slot_img[86:122, 40:132]

    result = "".join([get_slot_value_single_number(slot_img, i) for i in range(4)])
    # print(f"Slot value: {result}")
    return int(result) if result else 0

    # check the yellow color
    hsv = cv2.cvtColor(slot_img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(
        hsv,
        np.array([20, 100, 100], dtype=np.uint8),
        np.array([30, 255, 255], dtype=np.uint8),
    )
    _, thresh = cv2.threshold(mask, 150, 255, cv2.THRESH_BINARY)
    res = thresh
    res = cv2.blur(thresh, (3, 3))
    res = cv2.equalizeHist(res)
    # res = (res > 20).astype(np.uint8) * 255
    # res = cv2.bitwise_not(res)

    # remove noise
    kernel = np.ones((3, 3), np.uint8)
    res = cv2.dilate(res, kernel, iterations=1)
    res = cv2.erode(res, kernel, iterations=1)
    res = cv2.morphologyEx(res, cv2.MORPH_CLOSE, kernel)
    res = cv2.morphologyEx(res, cv2.MORPH_OPEN, kernel)

    res = (res > 20).astype(np.uint8) * 255

    # show the processed image
    # cv2.imshow('slot_img', res)
    # cv2.waitKey(0)

    # import random

    # # save the image to file
    # cv2.imwrite(f'slot_img_{random.randint(0, 1000)}.png', res)

    # text = pytesseract.image_to_string(res, config='--psm 7 -c tessedit_char_whitelist=0123456789')

    # convert to Image.Image
    res = Image.fromarray(res)
    # text = ocr.classification(res)
    result = ocr.classification(res, probability=True)
    digits = []
    for i in result['probability']:
        digits.append(result['charsets'][i.index(max(i))])

    # Extract numbers from text
    cost = ''.join(filter(str.isdigit, digits))

    # cost = "3"
    return int(cost) if cost else 0


def match_template_at_position(image: np.ndarray, template: np.ndarray, x: int) -> bool:
    """Check if template matches at given position with optimized comparison."""
    if x + template.shape[1] > image.shape[1]:
        return False

    # Extract the region of interest (ROI) from the budget image
    roi = np.bitwise_and(image[:, x:x + template.shape[1]], template)

    diff = cv2.absdiff(roi, template)
    non_zero_count = np.count_nonzero(diff)
    # total_pixels = np.prod(roi.shape)

    # return non_zero_count / total_pixels < 0.05
    return non_zero_count < 40


def get_budgets(screen: np.ndarray) -> tuple[int, int]:
    """
    Extract budget value from the screen.
    Assumes the screen is a NumPy array in BGR format.
    :param screen: Input screen as a NumPy array.
    :return: A tuple containing the budget and max budget.
    """

    budget_img = screen[14:72, 1106:1552]
    # budget_img = screen
    budget_img = budget_img[8:54, :]

    # check the yellow color
    hsv = cv2.cvtColor(budget_img, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([20, 100, 100], dtype=np.uint8), np.array([30, 255, 255], dtype=np.uint8))
    _, thresh = cv2.threshold(mask, 150, 255, cv2.THRESH_BINARY)
    _, budget_img = cv2.threshold(thresh, 150, 255, cv2.THRESH_BINARY)

    found_numbers: list[tuple[int, int]] = []  # (x_position, character_index)

    x = 0
    min_width = min(template.shape[1] for template in budget_text_templates)

    while x <= budget_img.shape[1] - min_width:
        for i, template in enumerate(budget_text_templates):
            if match_template_at_position(budget_img, template, x):
                found_numbers.append((x, i))
                x += template.shape[1]
                break
        else:
            x += 1

    found_numbers.sort(key=lambda x: x[0])
    # print(f"Found numbers: {found_numbers}")
    # for i, (x_pos, char_idx) in enumerate(found_numbers):
    #     print(f"Found number: {idx_to_char[char_idx]} at position {x_pos}")

    remove_indices = set()
    for i in range(len(found_numbers) - 1):
        if found_numbers[i + 1][0] - found_numbers[i][0] < 10:
            remove_indices.add(i)
    found_numbers = [x for idx, x in enumerate(found_numbers) if idx not in remove_indices]

    number = ''.join([str(idx_to_char[i[1]]) for i in found_numbers])
    numbers = number.split('/')

    budget = int(numbers[0]) if numbers[0] else 0
    max_budget = int(numbers[1]) if len(numbers) > 1 and numbers[1] else 0
    # print(f"Budget: {budget}, Max budget: {max_budget}")

    return budget, max_budget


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
