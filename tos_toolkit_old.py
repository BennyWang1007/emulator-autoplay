import os
import sys
import time

import cv2

from script_kit import Box, MatLike, timeit


POINT_TYPE = tuple[int, int]

MATCHING_THRESHOLD = 0.8


# SCREEN_WIDTH_TO_CARD_INNER_SIZE = {
#     900: 132
# }

SCREEN_WIDTH_TO_CARD_OUTER_SIZE = {
    900: 140
}

# outer left top position, width: [pos1_x, pos2_x, pos3_x, ...]
SCREEN_WIDTH_TO_CARD_POS_X_OUTER = {
    900: [8, 157, 306, 455, 604, 753]
}

# # inner left top position, width: [pos1_x, pos2_x, pos3_x, ...]
# SCREEN_WIDTH_TO_CARD_POS_X_INNER = {
#     900: [11, 160, 309, 458, 607, 756]
# }

# outer left top position, height: pos_y
SCREEN_HEIGHT_TO_CARD_POS_Y_OUTER = {
    1600: 573
}

SCREEN_HEIGHT_TO_CARD_POS_Y_OUTER_UNAVAIL = {
    1600: 583
}

# # inner left top position, height: pos_y
# SCREEN_HEIGHT_TO_CARD_POS_Y_INNER = {
#     1600: 577
# }

SCREEN_SIZE_TO_CARD_SAFEZONE_X = {
    (900, 1600): [27, 176, 325, 474, 623, 772]
}

SCREEN_SIZE_TO_CARD_SAFEZONE_Y_AVAIL = {
    # (900, 1600): 622
    (900, 1600): 632
}

SCREEN_SIZE_TO_UNAVAIL_OFFSET_Y = {
    (900, 1600): 10
}

SCREEN_SIZE_TO_CARD_SAFEZONE_SIZE = {
    # (900, 1600): (100, 70)
    (900, 1600): (60, 60)
}


def calculate_card_safezone_boxes() -> dict[POINT_TYPE, list[Box]]:
    result: dict[POINT_TYPE, list[Box]] = {}
    for screen_size in SCREEN_SIZE_TO_CARD_SAFEZONE_X.keys():
        pos_x_list = SCREEN_SIZE_TO_CARD_SAFEZONE_X[screen_size]
        pos_y = SCREEN_SIZE_TO_CARD_SAFEZONE_Y_AVAIL[screen_size]
        size = SCREEN_SIZE_TO_CARD_SAFEZONE_SIZE[screen_size]
        boxes: list[Box] = []
        for pos_x in pos_x_list:
            box = Box(pos_x, pos_y, size[0], size[1], width_height=True)
            boxes.append(box)
        result[screen_size] = boxes
    return result


def calculate_card_safezone_boxes_unavail() -> dict[POINT_TYPE, list[Box]]:
    result: dict[POINT_TYPE, list[Box]] = {}
    for screen_size in SCREEN_SIZE_TO_CARD_SAFEZONE_X.keys():
        pos_x_list = SCREEN_SIZE_TO_CARD_SAFEZONE_X[screen_size]
        pos_y = SCREEN_SIZE_TO_CARD_SAFEZONE_Y_AVAIL[screen_size] + SCREEN_SIZE_TO_UNAVAIL_OFFSET_Y[screen_size]
        size = SCREEN_SIZE_TO_CARD_SAFEZONE_SIZE[screen_size]
        boxes: list[Box] = []
        for pos_x in pos_x_list:
            box = Box(pos_x, pos_y, size[0], size[1], width_height=True)
            boxes.append(box)
        result[screen_size] = boxes
    return result


def card_template_transform(image: MatLike, screen_size: POINT_TYPE) -> MatLike:
    assert image.shape == (160, 160, 3), "Input image must be 160x160 RGB."
    assert screen_size in SCREEN_SIZE_TO_CARD_SAFEZONE_SIZE, "Unsupported screen size."

    target_width_height = SCREEN_WIDTH_TO_CARD_OUTER_SIZE[screen_size[0]]
    return cv2.resize(image, (target_width_height, target_width_height), interpolation=cv2.INTER_AREA)


def calculate_card_safezone_dx_dy() -> dict[POINT_TYPE, tuple[int, int]]:
    result: dict[POINT_TYPE, tuple[int, int]] = {}
    for screen_size in SCREEN_SIZE_TO_CARD_SAFEZONE_X.keys():
        start_x = SCREEN_SIZE_TO_CARD_SAFEZONE_X[screen_size][0] - SCREEN_WIDTH_TO_CARD_POS_X_OUTER[screen_size[0]][0]
        start_y = SCREEN_SIZE_TO_CARD_SAFEZONE_Y_AVAIL[screen_size] - SCREEN_HEIGHT_TO_CARD_POS_Y_OUTER[screen_size[1]]
        result[screen_size] = (start_x, start_y)
    return result


SCREEN_SIZE_TO_CARD_SAFEZONE_BOX: dict[POINT_TYPE, list[Box]] = calculate_card_safezone_boxes()
SCREEN_SIZE_TO_CARD_SAFEZONE_BOX_UNAVAIL: dict[POINT_TYPE, list[Box]] = calculate_card_safezone_boxes_unavail()
SCREEN_SIZE_TO_CARD_SAFEZONE_DX_DY: dict[POINT_TYPE, tuple[int, int]] = calculate_card_safezone_dx_dy()


def get_card_safezone_template(card_image: MatLike, screen_size: POINT_TYPE) -> MatLike:
    """Extract the safezone area from the card image based on screen size."""
    assert screen_size in SCREEN_SIZE_TO_CARD_SAFEZONE_SIZE, "Unsupported screen size."
    supposed_width_height = SCREEN_WIDTH_TO_CARD_OUTER_SIZE[screen_size[0]]
    assert card_image.shape == (supposed_width_height, supposed_width_height, 3), "Input image must match the safezone size."
    # assert card_image.shape == (160, 160, 3), "Input image must match the safezone size."

    dx, dy = SCREEN_SIZE_TO_CARD_SAFEZONE_DX_DY[screen_size]
    safezone_width, safezone_height = SCREEN_SIZE_TO_CARD_SAFEZONE_SIZE[screen_size]
    safezone_image = card_image[dy:dy + safezone_height, dx:dx + safezone_width]
    return safezone_image


TOS_ASSETS_TEXTURE2D_PATH = R"D:\Users\benny\LDPlayerSharedFolder\TOS_assets\export\Texture2D"


def load_all_card_safezone_templates(screen_size: POINT_TYPE) -> dict[int, MatLike]:
    """Load all card safezone templates for the given screen size."""
    template_original: dict[int, MatLike] = {}
    # counter = 0
    # read files named {id}i.png in TOS_ASSETS_TEXTURE2D_PATH
    for filename in os.listdir(TOS_ASSETS_TEXTURE2D_PATH):
        if filename.endswith("i.png"):
            card_id_str = filename[:-5]
            if card_id_str.isdigit():
                # counter += 1
                # if counter % 500 == 0:
                #     print(f"Loaded {counter} card templates...")
                card_id = int(card_id_str)
                image = cv2.imread(os.path.join(TOS_ASSETS_TEXTURE2D_PATH, filename), cv2.IMREAD_COLOR_BGR)
                if image is not None:
                    # image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
                    if image.shape[0] == 160:  # height is 160, it's a 合體 card
                        template_original[card_id] = image
                        print(f"Warning: card id {card_id} is a 合體 card, using original image as template.")
                        continue

                    if image.shape[0] < 160 or image.shape[1] < 160:
                        print(f"Warning: card id {card_id} image size is smaller than 160x160, skipping.")
                        continue

                    template_original[card_id] = image[0:160, 0:160]  # crop to 160x160
                    # assert template_original[card_id].shape == (160, 160, 3), "Cropped image must be 160x160 RGB."

    template_safezone: dict[int, MatLike] = {}
    for card_id in sorted(template_original.keys()):
        card_image = template_original[card_id]
        assert card_image.shape == (160, 160, 3), "Card image must be 160x160 RGB."
        try:
            card_image = card_template_transform(card_image, screen_size)
            safezone_image = get_card_safezone_template(card_image, screen_size)
            template_safezone[card_id] = safezone_image
        except AssertionError:
            print(f"Error processing card id {card_id}: {sys.exc_info()[1]}")
            print(card_image.shape)
    return template_safezone


template_safezone_cache: dict[int, MatLike] = {}
template_safezone_blur_cache: dict[int, MatLike] = {}


@timeit
def get_member_ids_and_avails(screen_image: MatLike, screen_size: POINT_TYPE) -> list[tuple[int, bool]]:
    """Get member card ids and their availability from the screen image."""
    results: list[tuple[int, bool]] = []
    for i, (safezone_box, unavail_box) in enumerate(
        zip(SCREEN_SIZE_TO_CARD_SAFEZONE_BOX[screen_size], SCREEN_SIZE_TO_CARD_SAFEZONE_BOX_UNAVAIL[screen_size])
    ):
        image_safezone = screen_image[safezone_box.y1:safezone_box.y2, safezone_box.x1:safezone_box.x2]
        image_safezone_unavail = screen_image[unavail_box.y1:unavail_box.y2, unavail_box.x1:unavail_box.x2]
        image_safezone_blur = cv2.GaussianBlur(image_safezone, (5, 5), 0)
        image_safezone_unavail_blur = cv2.GaussianBlur(image_safezone_unavail, (5, 5), 0)

        max_val = 0.0
        result_id = -1
        avail = True
        for card_id, template_blur in template_safezone_blur_cache.items():
            # match available
            result = cv2.matchTemplate(image_safezone_blur, template_blur, cv2.TM_CCOEFF_NORMED)
            _, local_max_val, _, _ = cv2.minMaxLoc(result)
            if local_max_val > max_val:
                max_val = local_max_val
                result_id = card_id
                avail = True
            # match unavailable
            result_unavail = cv2.matchTemplate(image_safezone_unavail_blur, template_blur, cv2.TM_CCOEFF_NORMED)
            _, local_max_val_unavail, _, _ = cv2.minMaxLoc(result_unavail)
            if local_max_val_unavail > max_val:
                max_val = local_max_val_unavail
                result_id = card_id
                avail = False

        # avail_str = "avail" if avail else "unavail"
        # print(f"Position {i}: Best match card id {result_id}({avail_str}) with score {max_val:.4f}")

        if max_val >= 0.8:
            results.append((result_id, avail))
        else:
            results.append((-1, False))

    return results


def test_similarity_at_pos_with_id(screen_image: MatLike, screen_size: POINT_TYPE, pos_index: int, card_id: int) -> tuple[float, float]:
    """Test similarity at a specific position with a specific card id."""
    safezone_box = SCREEN_SIZE_TO_CARD_SAFEZONE_BOX[screen_size][pos_index]
    safezone_box_unavail = SCREEN_SIZE_TO_CARD_SAFEZONE_BOX_UNAVAIL[screen_size][pos_index]
    image_safezone = screen_image[safezone_box.y1:safezone_box.y2, safezone_box.x1:safezone_box.x2]
    image_safezone_unavail = screen_image[
        safezone_box_unavail.y1:safezone_box_unavail.y2,
        safezone_box_unavail.x1:safezone_box_unavail.x2
    ]
    image_safezone_blur = cv2.GaussianBlur(image_safezone, (5, 5), 0)
    image_safezone_unavail_blur = cv2.GaussianBlur(image_safezone_unavail, (5, 5), 0)
    # template = template_safezone_cache[card_id]
    template = template_safezone_blur_cache[card_id]
    result = cv2.matchTemplate(image_safezone_blur, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, _ = cv2.minMaxLoc(result)
    result_unavail = cv2.matchTemplate(image_safezone_unavail_blur, template, cv2.TM_CCOEFF_NORMED)
    _, max_val_unavail, _, _ = cv2.minMaxLoc(result_unavail)
    return max_val, max_val_unavail


def test_position_and_avail(screen_image: MatLike, screen_size: POINT_TYPE, pos_index: int, card_id: int) -> tuple[bool, bool]:
    """Return whether the card at the given position matches the given card id and its availability."""
    avail, unavail = test_similarity_at_pos_with_id(screen_image, screen_size, pos_index, card_id)
    if avail < MATCHING_THRESHOLD and unavail < MATCHING_THRESHOLD:
        return False, False
    return True, avail >= unavail


NAME_TO_ID: dict[str, int] = {
    "moriarty": 10774,
    # "莫里亞蒂": 10774,
    "terry": 2771,
}


def name_to_id(name: str) -> int:
    return NAME_TO_ID.get(name, -1)


if __name__ == "__main__":

    print(SCREEN_SIZE_TO_CARD_SAFEZONE_BOX)
    print(SCREEN_SIZE_TO_CARD_SAFEZONE_DX_DY)

    screen_image_path = R"E:\screenshot_2025-11-01_01-36-53.png"
    # [(6684, True), (10907, True), (10907, True), (11043, True), (11029, True), (11029, True)]

    screen_image_path = R"C:\Users\benny\Desktop\Python\script\tos_material\screenshots\battle_terry_emilia.png"
    # [(2771, True), (10857, True), (2924, False), (2092, False), (2924, True), (2771, True)]

    screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)

    print("Loading card safezone templates...")
    start_time = time.time()
    template_safezone_cache = load_all_card_safezone_templates((900, 1600))
    template_safezone_blur_cache = {card_id: cv2.GaussianBlur(template, (5, 5), 0) for card_id, template in template_safezone_cache.items()}
    print(f"Loaded {len(template_safezone_cache)} card safezone templates in {time.time() - start_time:.2f} seconds.")

    result_tuples = get_member_ids_and_avails(screen_image, (900, 1600))
    print("Matched card Results (ID, Available):", result_tuples)

    # test_similarity_at_pos_with_id(screen_image, (900, 1600), 0, 10774)
    # test_similarity_at_pos_with_id(screen_image, (900, 1600), 1, 10907)
    # test_similarity_at_pos_with_id(screen_image, (900, 1600), 2, 10907)
    # test_similarity_at_pos_with_id(screen_image, (900, 1600), 3, 11043)
    # test_similarity_at_pos_with_id(screen_image, (900, 1600), 4, 11029)
    # test_similarity_at_pos_with_id(screen_image, (900, 1600), 5, 11029)

    print(test_position_and_avail(screen_image, (900, 1600), 0, name_to_id("terry")))
    print(test_position_and_avail(screen_image, (900, 1600), 3, 2771))
    print(test_position_and_avail(screen_image, (900, 1600), 3, 2092))

    # cv2.waitKey(0)
    # cv2.destroyAllWindows()
