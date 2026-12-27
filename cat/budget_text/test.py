import time

import cv2
import ddddocr
import numpy as np
import pytesseract
from PIL import Image
from tqdm import tqdm

image_names = ["budget", "budget2", "budget3", "budget4"]
images = [cv2.imread(f"{image}.png") for image in image_names]
images = [cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) for image in images]


TEST_COUNT = 100

start_time = time.time()

# for _ in range(TEST_COUNT):
for _ in tqdm(range(TEST_COUNT)):
    for i, image in enumerate(images):
        config = r"--oem 3 --psm 7 -c tessedit_char_whitelist=1234567890/"
        budget_text = pytesseract.image_to_string(image, lang='eng', config=config)
        text = pytesseract.image_to_string(image, config=config)
        # print(f"Image {i}: {text}")

print(f"Time: {time.time() - start_time}")


ocr = ddddocr.DdddOcr()
ocr.set_ranges("numbers" + "/")

start_time = time.time()

for _ in range(TEST_COUNT):
    for i, image in enumerate(images):
        new_image = Image.fromarray(image)
        result = ocr.classification(new_image)
        # print(f"Image {i}: {result}")

print(f"Time: {time.time() - start_time}")


num_list = {
    '0': '0',
    '1': '1',
    '2': '2',
    '3': '3',
    '4': "4",
    '5': '5',
    '6': '6',
    '7': '7',
    '8': '8',
    '9': '9',
    '/': 'slash',
}

text_templates = [cv2.imread(f'{name}.png', cv2.IMREAD_GRAYSCALE) for key, name in num_list.items()]

idx_to_char = {i: key for i, key in enumerate(num_list.keys())}
char_to_idx = {key: i for i, key in enumerate(num_list.keys())}

start_time = time.time()

for _ in range(TEST_COUNT):
    for j, image in enumerate(images):
        found_numbers: list = []  # (x, template_index)

        for i, template in enumerate(text_templates):
            res = cv2.matchTemplate(image, template, cv2.TM_CCOEFF_NORMED)
            loc = np.where(res >= 0.85)
            for pt in zip(*loc[::-1]):
                found_numbers.append((pt[0], i))

        found_numbers.sort(key=lambda x: x[0])
        for i in range(len(found_numbers) - 1):
            if found_numbers[i + 1][0] - found_numbers[i][0] < 10:
                found_numbers[i] = None

        found_numbers = [x for x in found_numbers if x is not None]
        # print(f"Found numbers: {found_numbers}")
        number = ''.join([str(idx_to_char[i[1]]) for i in found_numbers])
        numbers = number.split('/')
        # budget, max_budget = int(numbers[0]), int(numbers[1])
        budget = int(numbers[0]) if numbers[0] else 0
        max_budget = int(numbers[1]) if len(numbers) > 1 and numbers[1] else 0

        # print(f"Image {j}: {budget} / {max_budget}")

print(f"Time: {time.time() - start_time}")
