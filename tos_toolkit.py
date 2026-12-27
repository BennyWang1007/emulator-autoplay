import concurrent.futures
import os
# import sys
import threading
import time
from collections.abc import Callable
from typing import TypedDict

import cv2

from script_kit import Box, MatLike, timeit


POINT_TYPE = tuple[int, int]


class ScreenResolutionConfig(TypedDict, total=True):
    # Static base configuration keys
    card_outer_size: int
    card_pos_x_outer: list[int]
    card_pos_y_outer: int
    card_pos_y_outer_unavail: int
    card_safezone_x: list[int]
    card_safezone_y_avail: int
    unavail_offset_y: int
    card_safezone_size: tuple[int, int]
    rune_left_up: tuple[int, int]
    coleader_x: int

    # # Dynamically calculated runtime keys
    # card_safezone_boxes: list[Box]
    # card_safezone_boxes_unavail: list[Box]
    # safezone_dx_dy: tuple[int, int]


class CardScreenAnalyzer:
    MATCHING_THRESHOLD: float = 0.8
    TOS_ASSETS_TEXTURE2D_PATH: str = R"C:\Users\User\Documents\XuanZhi9\LDPlayerSharedFolder\TOS_assets\export\Texture2D"

    SUPPORTED_SCREEN_SIZES: list[tuple[int, int]] = [(900, 1600)]

    NAME_TO_ID: dict[str, int] = {
        "莫里亞蒂": 10774,
        "terry": 2771,
        "第七王子‧ 洛伊德": 11029,
        "三重詠唱‧ 洛伊德": 11043,
        "川尻浩作": 10907,
        "雷姆": 10852,
        "月下的眸光 ‧ 鬼化雷姆": 10853,
        "拉姆": 10854,
        "奧托 ‧ 蘇文與菲魯菲": 10855,
        "菲魯特": 10856,
        "愛蜜莉雅與帕克": 10857,
        "銀髮天使・愛蜜莉雅": 10872,
        "光榮傳遞・喬治": 10784,
        "祈愛的聖女・艾莉亞": 10777,
        "阿賴耶識": 11128,
        "帝釋天": 11129,
    }
    # COLEADER_X = {
    #     (900, 1600): 32
    # }

    SCREEN_CONFIGS: dict[tuple[int, int], ScreenResolutionConfig] = {
        (900, 1600): {
            "card_outer_size": 140,
            "card_pos_x_outer": [8, 157, 306, 455, 604, 753],
            "card_pos_y_outer": 573,
            "card_pos_y_outer_unavail": 583,
            "card_safezone_x": [27, 176, 325, 474, 623, 772],
            "card_safezone_y_avail": 632,
            "unavail_offset_y": 10,
            "card_safezone_size": (60, 60),
            "rune_left_up": (0, 770),
            "coleader_x": 32,
        },
        # extend to other resolutions here.
    }

    screen: MatLike
    screen_size: tuple[int, int]
    icon_size: int
    coleader_x: int
    safezone_dx: int
    safezone_dy: int
    card_lefts: list[int]
    card_top: int
    card_safezone_boxes: list[Box]
    card_safezone_boxes_unavail: list[Box]
    rune_size: int
    rune_left_up: tuple[int, int]
    _loader_thread: threading.Thread | None

    def __init__(self, screen_size: tuple[int, int], dont_load_templates: bool = False) -> None:

        self.template_safezone_cache: dict[int, MatLike] = {}
        self.template_safezone_blur_cache: dict[int, MatLike] = {}
        self.templates_ready: bool = False
        self.dont_load_templates: bool = dont_load_templates

        self.set_screen_size(screen_size)

    def set_screen_size(self, screen_size: tuple[int, int]) -> None:
        assert screen_size in self.SUPPORTED_SCREEN_SIZES, "Unsupported screen size."
        cfg: ScreenResolutionConfig = self.SCREEN_CONFIGS[screen_size]
        self.screen_size = screen_size
        self.icon_size = cfg["card_outer_size"]
        self.coleader_x = cfg["coleader_x"]
        self.safezone_dx, self.safezone_dy = self._calculate_card_safezone_dx_dy(cfg)

        self.card_lefts = cfg["card_pos_x_outer"]
        self.card_top = cfg["card_pos_y_outer"]
        self.card_safezone_boxes = self._calculate_card_safezone_boxes(cfg)
        self.card_safezone_boxes_unavail = self._calculate_card_safezone_boxes_unavail(cfg)
        self.rune_size = screen_size[0] // 6
        self.rune_left_up = cfg["rune_left_up"]

        self.template_safezone_cache = {}
        self.template_safezone_blur_cache = {}
        self.templates_ready = False
        self._loader_thread = None

        if not self.dont_load_templates:
            self.load_all_card_safezone_templates_async()

    def set_screen(self, screen_image: MatLike) -> None:
        self.screen = screen_image

    # ---------------------
    # Geometry Calculations
    # ---------------------
    @staticmethod
    def _calculate_card_safezone_boxes(cfg: ScreenResolutionConfig) -> list[Box]:
        pos_x_list: list[int] = cfg["card_safezone_x"]
        pos_y: int = cfg["card_safezone_y_avail"]
        size: tuple[int, int] = cfg["card_safezone_size"]
        boxes: list[Box] = [Box(x, pos_y, size[0], size[1], width_height=True) for x in pos_x_list]
        return boxes

    @staticmethod
    def _calculate_card_safezone_boxes_unavail(cfg: ScreenResolutionConfig) -> list[Box]:
        pos_x_list: list[int] = cfg["card_safezone_x"]
        pos_y: int = cfg["unavail_offset_y"] + cfg["card_safezone_y_avail"]
        size: tuple[int, int] = cfg["card_safezone_size"]
        boxes: list[Box] = [Box(x, pos_y, size[0], size[1], width_height=True) for x in pos_x_list]
        return boxes

    @staticmethod
    def _calculate_card_safezone_dx_dy(cfg: ScreenResolutionConfig) -> tuple[int, int]:
        start_x: int = cfg["card_safezone_x"][0] - cfg["card_pos_x_outer"][0]
        start_y: int = cfg["card_safezone_y_avail"] - cfg["card_pos_y_outer"]
        return (start_x, start_y)

    # ---------------------
    # Template Processing
    # ---------------------
    @staticmethod
    def card_template_resize(image: MatLike, target_size: int) -> MatLike:
        assert image.shape == (160, 160, 3), "Input image must be 160x160 RGB."
        return cv2.resize(image, (target_size, target_size), interpolation=cv2.INTER_AREA)

    def load_and_process_template(
        self,
        path: str,
        icon_size: int,
        get_card_safezone_template: Callable[[MatLike], MatLike],
    ) -> tuple[MatLike, MatLike] | tuple[None, None]:
        image: MatLike | None = cv2.imread(path, cv2.IMREAD_COLOR)
        if image is None or image.shape[0] < 160 or image.shape[1] < 160:
            return None, None
        image = image[:160, :160]
        image = CardScreenAnalyzer.card_template_resize(image, icon_size)
        safezone: MatLike = get_card_safezone_template(image)
        blur: MatLike = cv2.GaussianBlur(safezone, (5, 5), 0)
        return safezone, blur

    def load_all_card_safezone_templates(self) -> None:
        templates: dict[int, MatLike] = {}
        blurred: dict[int, MatLike] = {}
        paths: list[tuple[int, str]] = [
            (int(fname[:-5]), os.path.join(self.TOS_ASSETS_TEXTURE2D_PATH, fname))
            for fname in os.listdir(self.TOS_ASSETS_TEXTURE2D_PATH)
            if fname.endswith("i.png") and fname[:-5].isdigit()
        ]

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            futures: dict[concurrent.futures.Future[tuple[MatLike, MatLike] | tuple[None, None]], int] = {
                executor.submit(
                    self.load_and_process_template,
                    path,
                    self.icon_size,
                    self.get_card_safezone_template,
                ): card_id
                for card_id, path in paths
            }
            for future in concurrent.futures.as_completed(futures):
                cid: int = futures[future]
                result: tuple[MatLike, MatLike] | tuple[None, None] = future.result()
                if result is None or result[0] is None:
                    continue
                templates[cid], blurred[cid] = result

        self.template_safezone_cache = templates
        self.template_safezone_blur_cache = blurred
        print(f"Loaded {len(templates)} card templates.")
        self.templates_ready = True

    def get_card_safezone_template(self, card_image: MatLike) -> MatLike:
        screen_size: tuple[int, int] = self.screen_size
        supposed_wh: int = self.icon_size
        assert card_image.shape == (supposed_wh, supposed_wh, 3), "Card image must match the safezone size."
        dx, dy = self.safezone_dx, self.safezone_dy
        w, h = self.SCREEN_CONFIGS[screen_size]["card_safezone_size"]
        return card_image[dy:dy + h, dx:dx + w]

    def load_all_card_safezone_templates_async(self) -> None:
        if self._loader_thread and self._loader_thread.is_alive():
            print("Template loading already in progress.")
            return

        self._loader_thread = threading.Thread(
            target=self.load_all_card_safezone_templates,
            daemon=True,
        )
        self._loader_thread.start()

    # ---------------------
    # Matching Operations
    # ---------------------
    @timeit
    def get_member_ids_and_avails(self) -> list[tuple[int, bool]]:
        results: list[tuple[int, bool]] = []

        safezones: list[Box] = self.card_safezone_boxes
        unavails: list[Box] = self.card_safezone_boxes_unavail

        for safezone, unavail_zone in zip(safezones, unavails):
            img_safe: MatLike = cv2.GaussianBlur(self.screen[safezone.y1:safezone.y2, safezone.x1:safezone.x2], (5, 5), 0)
            img_unavail: MatLike = cv2.GaussianBlur(self.screen[unavail_zone.y1:unavail_zone.y2, unavail_zone.x1:unavail_zone.x2], (5, 5), 0)
            max_val: float = 0.0
            card_id: int = -1
            avail: bool = True

            for cid, tmpl_blur in self.template_safezone_blur_cache.items():
                res_avail: MatLike = cv2.matchTemplate(img_safe, tmpl_blur, cv2.TM_CCOEFF_NORMED)
                res_unavail: MatLike = cv2.matchTemplate(img_unavail, tmpl_blur, cv2.TM_CCOEFF_NORMED)
                _, max_a, _, _ = cv2.minMaxLoc(res_avail)
                _, max_u, _, _ = cv2.minMaxLoc(res_unavail)

                if max_a > max_val:
                    max_val, card_id, avail = max_a, cid, True
                if max_u > max_val:
                    max_val, card_id, avail = max_u, cid, False

            if max_val >= self.MATCHING_THRESHOLD:
                results.append((card_id, avail))
            else:
                results.append((-1, False))
        return results

    def test_similarity_at_pos_with_id(self, pos_index: int, card_id: int) -> tuple[float, float]:
        safezone: Box = self.card_safezone_boxes[pos_index]
        unavail: Box = self.card_safezone_boxes_unavail[pos_index]

        img_avail: MatLike = cv2.GaussianBlur(self.screen[safezone.y1:safezone.y2, safezone.x1:safezone.x2], (5, 5), 0)
        img_unavail: MatLike = cv2.GaussianBlur(self.screen[unavail.y1:unavail.y2, unavail.x1:unavail.x2], (5, 5), 0)
        tmpl: MatLike = self.template_safezone_blur_cache[card_id]

        res_a: MatLike = cv2.matchTemplate(img_avail, tmpl, cv2.TM_CCOEFF_NORMED)
        res_u: MatLike = cv2.matchTemplate(img_unavail, tmpl, cv2.TM_CCOEFF_NORMED)
        _, max_a, _, _ = cv2.minMaxLoc(res_a)
        _, max_u, _, _ = cv2.minMaxLoc(res_u)
        return max_a, max_u

    def test_position_and_avail(self, pos_index: int, card_id: int) -> tuple[bool, bool]:
        val_a, val_u = self.test_similarity_at_pos_with_id(pos_index, card_id)
        if val_a < self.MATCHING_THRESHOLD and val_u < self.MATCHING_THRESHOLD:
            return False, False
        return True, val_a >= val_u

    # (808, 594), (857, 594)
    def test_double_skill_avail(self, pos_index: int) -> tuple[bool, bool]:
        double_dx_dy1: tuple[int, int] = (808 - 753, 594 - 573)
        double_dx_dy2: tuple[int, int] = (857 - 753, 594 - 573)
        x1: int = self.card_lefts[pos_index] + double_dx_dy1[0]
        y1: int = self.card_top + double_dx_dy1[1]
        image_crop1: MatLike = self.screen[y1:y1 + 20, x1:x1 + 20]
        x2: int = self.card_lefts[pos_index] + double_dx_dy2[0]
        y2: int = self.card_top + double_dx_dy2[1]
        image_crop2: MatLike = self.screen[y2:y2 + 20, x2:x2 + 20]
        template_path: str = R"C:\Users\benny\Desktop\Python\script\tos_material\double_skill_avail.png"
        img = cv2.imread(template_path, cv2.IMREAD_COLOR)
        assert img is not None, f"Failed to load template from {template_path}"
        template: MatLike = img
        mask: MatLike = template[:, :, 3]
        template = template[:, :, :3]
        # template = cv2.imread(template_path, cv2.IMREAD_COLOR_BGR)
        res1: MatLike = cv2.matchTemplate(image_crop1, template, cv2.TM_CCOEFF_NORMED, mask=mask)
        res2: MatLike = cv2.matchTemplate(image_crop2, template, cv2.TM_CCOEFF_NORMED, mask=mask)
        _, val_a1, _, _ = cv2.minMaxLoc(res1)
        _, val_a2, _, _ = cv2.minMaxLoc(res2)
        # print(f"Double Skill Avail Test at pos {pos_index}: values = ({val_a1:.4f}, {val_a2:.4f})")
        return val_a1 >= 0.4, val_a2 >= 0.4

    @classmethod
    def name_to_id(cls, name: str) -> int:
        return cls.NAME_TO_ID.get(name, -1)

    def test_choose_coleader(self, name: str) -> tuple[bool, POINT_TYPE]:
        card_id: int = self.name_to_id(name)
        if card_id == -1:
            return False, (0, 0)
        x1: int = self.coleader_x
        x2: int = self.coleader_x + self.icon_size
        test_image: MatLike = self.screen[:, x1:x2]
        res: MatLike = cv2.matchTemplate(test_image, self.template_safezone_cache[card_id], cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val >= self.MATCHING_THRESHOLD:
            dx, dy = self.safezone_dx, self.safezone_dy
            pos: tuple[int, int] = (max_loc[0] - dx + self.icon_size // 2, max_loc[1] - dy + self.icon_size // 2)
            return True, (pos[0] + x1, pos[1])
        return False, (0, 0)

    # CHRONO_PATH = R"C:\Users\benny\Desktop\Python\script\tos_material\chrono_8.png"
    CHRONO_DIR: str = R"C:\Users\benny\Desktop\Python\script\tos_material"

    def test_chrono_icon(self) -> tuple[bool, POINT_TYPE]:
        chrono_template_names: list[str] = ["chrono_4.png", "chrono_6.png", "chrono_8.png"]
        loaded_templates = [
            cv2.imread(os.path.join(self.CHRONO_DIR, tmpl_name), cv2.IMREAD_UNCHANGED)
            for tmpl_name in chrono_template_names
        ]

        for chrono_template in loaded_templates:
            assert chrono_template is not None, "Failed to load chrono template."

        chrono_templates: list[MatLike] = [tmpl for tmpl in loaded_templates if tmpl is not None]

        chrono_size: int = chrono_templates[0].shape[0]
        for chrono_template in chrono_templates:
            assert chrono_template is not None, "Failed to load chrono template."
            assert chrono_template.shape[2] == 4, "Chrono template must have 4 channels."
            assert chrono_template.shape[0] == chrono_size and chrono_template.shape[1] == chrono_size, "All chrono templates must have the same size."

        masks: list[MatLike] = [chrono_template[:, :, 3] for chrono_template in chrono_templates]
        chrono_templates = [chrono_template[:, :, :3] for chrono_template in chrono_templates]

        start_pos: tuple[int, int] = self.rune_left_up
        # similarities = []
        for x in range(6):
            for y in range(5):
                x1: int = start_pos[0] + x * self.rune_size
                y1: int = start_pos[1] + y * self.rune_size
                screen_crop: MatLike = self.screen[y1:y1 + chrono_size, x1:x1 + chrono_size]
                # cv2.imshow("Screen Crop", screen_crop)
                # cv2.waitKey(0)

                results: list[MatLike] = [
                    cv2.matchTemplate(screen_crop, tmpl, cv2.TM_CCOEFF_NORMED, mask=mask)
                    for tmpl, mask in zip(chrono_templates, masks)
                ]

                # _, max_val, _, max_loc = cv2.minMaxLoc(res)
                max_vals: list[float] = []
                for res in results:
                    _, max_val, _, _ = cv2.minMaxLoc(res)
                    max_vals.append(max_val)
                max_val_found: float = max(max_vals)
                # similarities.append(max_val)
                # print(f"Chrono icon test at ({x1}, {y1}): max similarity = {max_val:.4f}")
                if max_val_found >= self.MATCHING_THRESHOLD:
                    return True, (x, y)
        return False, (-1, -1)

    def grid_to_coords(self, grid_pos: POINT_TYPE) -> POINT_TYPE:
        """
        Convert grid position (x, y) to screen coordinates based on rune layout.
        """
        x, y = grid_pos
        screen_x: int = x * self.rune_size + self.rune_size // 2 + self.rune_left_up[0]
        screen_y: int = y * self.rune_size + self.rune_size // 2 + self.rune_left_up[1]
        return (screen_x, screen_y)

    def gen_simple_route(self, start_grid: POINT_TYPE, end_grid: POINT_TYPE) -> list[POINT_TYPE]:
        """
        Generate a simple linear route from start_grid to end_grid in given steps.

        E.g., start_grid=(3,2), end_grid=(0,0) -> [(3,2), (3,1), (2,1), (2,0), (1,0), (0,0)]

        Then convert to screen coordinates.
        """
        route: list[POINT_TYPE] = [start_grid]
        x, y = start_grid
        target_x, target_y = end_grid

        # Move horizontally and vertically to reach target
        while x != target_x or y != target_y:
            if x != target_x:
                x += 1 if target_x > x else -1
            elif y != target_y:
                y += 1 if target_y > y else -1
            route.append((x, y))

        # Convert grid positions to screen coordinates
        screen_route: list[POINT_TYPE] = [self.grid_to_coords((x, y)) for x, y in route]

        return screen_route

    def is_templates_ready(self) -> bool:
        return self.templates_ready


if __name__ == "__main__":

    screen_image_path = R"E:\screenshot_2025-11-01_01-36-53.png"
    # [(6684, True), (10907, True), (10907, True), (11043, True), (11029, True), (11029, True)]

    screen_image_path = R"C:\Users\benny\Desktop\Python\script\tos_material\screenshots\battle_terry_emilia.png"
    # [(2771, True), (10857, True), (2924, False), (2092, False), (2924, True), (2771, True)]

    screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
    assert screen_image is not None, f"Failed to load screen image from {screen_image_path}"

    # analyzer = CardScreenAnalyzer(screen_size=(900, 1600))
    # analyzer.set_screen(screen_image)
    # analyzer.load_all_card_safezone_templates()

    # result_tuples = analyzer.get_member_ids_and_avails()
    # print("Matched card Results (ID, Available):", result_tuples)

    # print(analyzer.test_position_and_avail(0, analyzer.name_to_id("terry")))
    # print(analyzer.test_position_and_avail(3, 2771))
    # print(analyzer.test_position_and_avail(3, 2092))

    # screen_image_path = R"C:\Users\benny\Desktop\Python\script\tos_material\screenshots\coleader_list_terry.png"
    # screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
    # analyzer.set_screen(screen_image)

    # test_name = "terry"
    # found, (x1, x2) = analyzer.test_choose_coleader(test_name)
    # print(f"Choose co-leader '{test_name}': Found={found}, X-range=({x1}, {x2})")

    # script_tool = ScriptTool()
    # adb_controller = AdbEventController(script_tool.device, android_device="LdPlayer")

    # script_tool.screencap()
    # screen_image = screen_image
    # analyzer.set_screen(script_tool.original_screen)

    # for pos in range(6):
    #     analyzer.test_double_skill_avail(pos)

    # screen_image_path = R"E:\battle_moriarty_chrono.png"
    # screen_image = cv2.imread(screen_image_path, cv2.IMREAD_COLOR_BGR)
    # analyzer.set_screen(screen_image)

    # found_chrono, (grid_x, grid_y) = analyzer.test_chrono_icon()
    # print(f"Chrono Icon Found={found_chrono}, Grid Position=({grid_x}, {grid_y})")

    # if found_chrono:
    #     route = analyzer.gen_simple_route((grid_x, grid_y), (0, -1))  # move to the leader icon
    #     print(f"Generated Route: {route}")
    #     adb_controller.route_move(route, max_offset=5)

    analyzer = CardScreenAnalyzer(screen_size=(900, 1600))
    analyzer.set_screen(screen_image)

    while not analyzer.templates_ready:
        print("Loading card templates...")
        time.sleep(1)
