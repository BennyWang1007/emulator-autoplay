import concurrent.futures
import os
import re
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import TypedDict

import cv2
import numpy as np
from cv2.typing import MatLike

from autoplay.config import config
from autoplay.core.geometry import Box
from autoplay.core.script_tool import timeit
from autoplay.games.tos import ASSET_DIR


POINT_TYPE = tuple[int, int]

SKILL_BOX_BELOW_INFO = 134     # from the top of the "i" to about the middle of its box


@dataclass(frozen=True)
class MergedCard:
    """A card that fills several positions of the team, because it merged with others (合體) or ate them (吞併)."""
    slot: int           # the leftmost position
    cells: int          # how many positions
    look: int           # id of the picture
    card_id: int        # whose picture it is
    ready: bool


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
    # For cards in the team during a battle. The leader sometimes flashes white and then scores only 0.79;
    # cards of other characters reach at most 0.7
    MEMBER_THRESHOLD: float = 0.75
    TOS_ASSETS_TEXTURE2D_PATH: str = str(config.tos_card_dir)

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
        "闇遊戲&歐西里斯的天空龍": 11271,
        "海馬瀨人&歐貝利斯克的巨神兵": 11272,
        "海馬瀨人&青眼白龍": 11262,
        "武藤遊戲&破壞龍鋼多拉": 11265,
        "盜賊基斯&左輪手槍龍": 11276,
        "超然焚烈· 提爾": 2002,
        "眾生天命 ‧ 主神奧丁": 6127,
        "破厄天弓 ‧ 帝鴻": 10842,
        "鯉躍天翔 ‧ 軒轅": 10841,
        "炎魔 ‧ 五河琴里": 11324,
        "狂戰士 ‧ 八舞耶俱矢與八舞夕弦": 11334,
        "天使 ‧ 鳶一折紙": 11338,
        "夢魘 ‧ 時崎狂三": 11330,
        "瑪莉安貝爾與格蘭貝爾": 10753,
        "貪嗔癡愛 ‧ 潘金蓮": 10620,
        "被封印的艾克佐迪亞": 11277,
    }
    # Some cards change their picture during a battle, for example after a skill. The new picture has an id of
    # its own, 60000 and up. The game files do not tell whose it is, so add it here; more about them in CARDS.md
    OTHER_LOOKS: dict[int, tuple[int, ...]] = {
        11029: (60163, 60164),                  # 第七王子 ‧ 洛伊德
        11031: (60165,),                        # 毒蛾 ‧ 蓮
        11043: (60166, 60167),                  # 三重詠唱 ‧ 洛伊德, nearly the same pictures as 60163 and 60164
        11129: (60189,),                        # 最勝龍雷 ‧ 帝釋天, with black hair
        11247: (60211, 60212, 60214, 60215),    # 無垠星河 ‧ 圖靈與百慕達
        11273: (60210,),                        # 城之內克也＆閃電之戰士 吉爾福德
        11330: (60225,),                        # 夢魘 ‧ 時崎狂三
    }
    # Pictures over several positions, other than those with the id of the card itself
    MERGED_LOOKS: dict[int, tuple[int, ...]] = {
        6728: (60221, 60222, 60223, 60224),     # 超越奇點 ‧ 圖靈與百慕達, by how many positions it fills
        11258: (60217, 60218, 60219, 60220),    # 無垠星河 ‧ 圖靈與百慕達 (同調), likewise
        11277: (60203,),                        # 被封印的艾克佐迪亞
    }
    BASE_LOOK: dict[int, int] = {look: card for all_looks in (OTHER_LOOKS, MERGED_LOOKS)
                                 for card, looks in all_looks.items() for look in looks}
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
        self.merged_cache: dict[int, tuple[int, MatLike]] = {}      # id: positions it fills, blurred safe zone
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
        self.merged_cache = {}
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
    ) -> tuple[MatLike, MatLike] | None:
        """The card's safe zone and a blurred copy of it, or None if the image is missing or too small."""
        image: MatLike | None = cv2.imread(path, cv2.IMREAD_COLOR)
        if image is None or image.shape[0] < 160 or image.shape[1] < 160:
            return None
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
            futures: dict[concurrent.futures.Future[tuple[MatLike, MatLike] | None], int] = {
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
                result: tuple[MatLike, MatLike] | None = future.result()
                if result is None:
                    continue
                templates[cid], blurred[cid] = result

        for fname in os.listdir(self.TOS_ASSETS_TEXTURE2D_PATH):
            if re.fullmatch(r"\d{4,5}\.png", fname):
                self._load_merged(int(fname[:-4]))

        self.template_safezone_cache = templates
        self.template_safezone_blur_cache = blurred
        print(f"Loaded {len(templates)} card templates.")
        self.templates_ready = True

    def load_cards(self, names: Iterable[str]) -> None:
        """Load only the named cards, which is much faster than loading every card."""
        for name in names:
            card_id = self.NAME_TO_ID.get(name)
            if card_id is None:
                raise ValueError(f"Unknown card {name!r}; add it to CardScreenAnalyzer.NAME_TO_ID")
            for look in (card_id, *self.OTHER_LOOKS.get(card_id, ())):
                path = os.path.join(self.TOS_ASSETS_TEXTURE2D_PATH, f"{look:04d}i.png")
                result = self.load_and_process_template(path, self.icon_size, self.get_card_safezone_template)
                if result is None:
                    raise FileNotFoundError(f"No usable image of {name} at {path}")
                self.template_safezone_cache[look], self.template_safezone_blur_cache[look] = result
            for look in (card_id, *self.MERGED_LOOKS.get(card_id, ())):
                if not self._load_merged(look) and look != card_id:
                    raise FileNotFoundError(f"No picture of {name} over several positions, {look:04d}.png; run sync_assets")

    def _load_merged(self, look: int) -> bool:
        """Load the picture of a card over several positions, if there is one: 160 pixels for each position."""
        path = os.path.join(self.TOS_ASSETS_TEXTURE2D_PATH, f"{look:04d}.png")
        image = cv2.imread(path) if os.path.isfile(path) else None
        if image is None or image.shape[0] != 160 or image.shape[1] % 160 or image.shape[1] < 320:
            return False
        cells = image.shape[1] // 160
        # On the screen it also fills the gaps between the positions
        width = self.card_lefts[cells - 1] - self.card_lefts[0] + self.icon_size
        image = cv2.resize(image, (width, self.icon_size), interpolation=cv2.INTER_AREA)
        height = self.SCREEN_CONFIGS[self.screen_size]["card_safezone_size"][1]
        safezone = image[self.safezone_dy:self.safezone_dy + height, self.safezone_dx:width - self.safezone_dx]
        self.merged_cache[look] = cells, cv2.GaussianBlur(safezone, (5, 5), 0)
        return True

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
        """Who is at each position of the team, out of all cards that are loaded; -1 for nobody known."""
        ids = np.array(list(self.template_safezone_blur_cache))
        cards = np.stack([self._restore(template).ravel() for template in self.template_safezone_blur_cache.values()])
        cards /= np.linalg.norm(cards, axis=1, keepdims=True) + 1e-6

        results: list[tuple[int, bool]] = []
        for boxes in zip(self.card_safezone_boxes, self.card_safezone_boxes_unavail):
            seen = np.stack([self._restore(self._blurred(box)).ravel() for box in boxes])
            seen /= np.linalg.norm(seen, axis=1, keepdims=True) + 1e-6
            scores = cards @ seen.T
            best = scores.max()
            if best < self.MATCHING_THRESHOLD:
                results.append((-1, False))
                continue
            # Some cards share a picture: prefer one that is known by name, then the newest
            candidates = {self.BASE_LOOK.get(int(card), int(card)) for card in ids[scores.max(axis=1) >= best - 0.002]}
            card_id = max(candidates, key=lambda card: (card in self.NAME_TO_ID.values(), card))
            results.append((card_id, bool(scores[:, 0].max() >= scores[:, 1].max())))
        for merged in self.find_merged_cards():
            results[merged.slot:merged.slot + merged.cells] = [(merged.card_id, merged.ready)] * merged.cells
        return results

    def find_merged_cards(self) -> list[MergedCard]:
        """The cards that fill several positions, from left to right, out of those that are loaded."""
        found = []
        for look, (cells, _) in self.merged_cache.items():
            for slot in range(len(self.card_lefts) - cells + 1):
                available, unavailable = self._merged_similarity(slot, look)
                score = max(available, unavailable)
                if score >= self.MATCHING_THRESHOLD:
                    found.append((score, MergedCard(slot, cells, look, self.BASE_LOOK.get(look, look), available >= unavailable)))
        # Some pictures are nearly the same: keep the best one at each place
        best: list[MergedCard] = []
        for _, card in sorted(found, key=lambda item: item[0], reverse=True):
            if all(card.slot + card.cells <= other.slot or other.slot + other.cells <= card.slot for other in best):
                best.append(card)
        return sorted(best, key=lambda card: card.slot)

    def _merged_similarity(self, slot: int, look: int) -> tuple[float, float]:
        """Like test_similarity_at_pos_with_id, for a card that starts at this position and fills several."""
        cells, template = self.merged_cache[look]
        if slot + cells > len(self.card_lefts):
            return -1.0, -1.0
        available, unavailable = self.card_safezone_boxes[slot], self.card_safezone_boxes_unavail[slot]
        width, height = template.shape[1], template.shape[0]
        a, u = (self._similarity(self._blurred(Box(box.x1, box.y1, width, height, width_height=True)), template)
                for box in (available, unavailable))
        return a, u

    def _blurred(self, box: Box) -> MatLike:
        return cv2.GaussianBlur(self.screen[box.y1:box.y2, box.x1:box.x2], (5, 5), 0)

    def test_similarity_at_pos_with_id(self, pos_index: int, card_id: int) -> tuple[float, float]:
        safezone: Box = self.card_safezone_boxes[pos_index]
        unavail: Box = self.card_safezone_boxes_unavail[pos_index]

        img_avail: MatLike = cv2.GaussianBlur(self.screen[safezone.y1:safezone.y2, safezone.x1:safezone.x2], (5, 5), 0)
        img_unavail: MatLike = cv2.GaussianBlur(self.screen[unavail.y1:unavail.y2, unavail.x1:unavail.x2], (5, 5), 0)
        tmpl: MatLike = self.template_safezone_blur_cache[card_id]

        return self._similarity(img_avail, tmpl), self._similarity(img_unavail, tmpl)

    @staticmethod
    def _similarity(image: MatLike, template: MatLike) -> float:
        """
        How alike two images of the same size are, from -1 to 1, whatever coloured light passes over them.

        A card in high spirits (亢奮) has a green band sweeping down over it, a tired one (疲憊) a red band
        sweeping up. It mixes one colour into the card, as strongly as it likes in each row. That leaves the
        same picture, only weaker and shifted, so every row is brought back to the same average and contrast.
        Green is ignored because the green band often leaves nothing of it.
        """
        a, b = CardScreenAnalyzer._restore(image), CardScreenAnalyzer._restore(template)
        return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))

    @staticmethod
    def _restore(pixels: MatLike) -> np.ndarray:
        rows = pixels[:, :, [0, 2]].astype(np.float32)
        rows -= rows.mean(axis=1, keepdims=True)
        contrast = np.sqrt((rows ** 2).mean(axis=(1, 2), keepdims=True))
        return rows / (contrast + 6)        # so that the noise of a plain row stays small

    def test_position_and_avail(self, pos_index: int, card_id: int) -> tuple[bool, bool]:
        """
        Whether the card is at this position, whatever it looks like now, and whether it can use a skill.

        (False, False) may also mean that it is hidden for a moment: the edge of a red band is nearly solid.
        """
        scores = [self.test_similarity_at_pos_with_id(pos_index, look)
                  for look in (card_id, *self.OTHER_LOOKS.get(card_id, ())) if look in self.template_safezone_blur_cache]
        # A card that fills several positions is at the leftmost
        scores += [self._merged_similarity(pos_index, look)
                   for look in (card_id, *self.MERGED_LOOKS.get(card_id, ())) if look in self.merged_cache]
        val_a, val_u = max(scores, key=max, default=(-1.0, -1.0))
        if max(val_a, val_u) < self.MEMBER_THRESHOLD:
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
        template_path: str = str(ASSET_DIR / "double_skill_avail.png")
        img = cv2.imread(template_path, cv2.IMREAD_UNCHANGED)  # keep alpha, used as the mask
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

    SKILL_INFO_COLUMN: tuple[int, int] = (700, 800)
    SKILL_INFO_GAP: int = 40            # two boxes are never this close

    def find_skill_boxes(self) -> list[int]:
        """
        Where to tap each skill in the open skill menu (y), from top to bottom; empty without a menu.

        Every box has the same round "i" in its corner, so this needs neither the text nor the number
        of skills nor the height of the boxes, which all differ from card to card.
        """
        icon = cv2.imread(str(ASSET_DIR / "skill_menu_info.png"))
        assert icon is not None, "skill_menu_info.png not found"
        left, right = self.SKILL_INFO_COLUMN
        scores = cv2.matchTemplate(self.screen[:, left:right], icon, cv2.TM_CCOEFF_NORMED).max(axis=1)
        boxes = []
        while scores.max() >= self.MATCHING_THRESHOLD:
            y = int(scores.argmax())
            boxes.append(y + SKILL_BOX_BELOW_INFO)
            scores[max(0, y - self.SKILL_INFO_GAP):y + self.SKILL_INFO_GAP] = -1
        return sorted(boxes)

    def is_tapping_runes(self) -> bool:
        """Whether a skill waits for runes to be tapped: red gems then mark where four runes meet."""
        gem = cv2.imread(str(ASSET_DIR / "tap_runes.png"))
        assert gem is not None, "tap_runes.png not found"
        reach = gem.shape[0] // 2 + 3
        left, top = self.rune_left_up
        scores = []
        for column in range(1, 6):
            for row in range(1, 5):
                x, y = left + column * self.rune_size, top + row * self.rune_size
                corner = self.screen[y - reach:y + reach, x - reach:x + reach]
                scores.append(cv2.matchTemplate(corner, gem, cv2.TM_CCOEFF_NORMED).max())
        return float(np.median(scores)) >= 0.6      # about 0.93, and at most 0.3 on other screens

    def is_skill_on(self, pos_index: int) -> bool:
        """Whether the card shows the crossed swords of a skill that stays on until it is tapped again."""
        icon = cv2.imread(str(ASSET_DIR / "skill_on.png"))
        assert icon is not None, "skill_on.png not found"
        x: int = self.card_lefts[pos_index] + self.icon_size // 2
        corner: MatLike = self.screen[self.card_top:self.card_top + 80, x:x + self.icon_size // 2 + 5]
        return float(cv2.matchTemplate(corner, icon, cv2.TM_CCOEFF_NORMED).max()) >= self.MATCHING_THRESHOLD

    # Left, top of skill_locked.png inside a card
    LOCK_OFFSET: tuple[int, int] = (5, 47)
    LOCK_THRESHOLD: float = 0.35        # locked cards score at least 0.48, others at most 0.2

    def is_skill_locked(self, pos_index: int) -> bool:
        """
        Whether chains cover the card (技能束縛), so its skill cannot be used.

        Only the pixels of the chains are compared, as the card shows in between. The badge in the
        corner is no use: it takes turns with other icons.
        """
        chains = cv2.imread(str(ASSET_DIR / "skill_locked.png"), cv2.IMREAD_UNCHANGED)
        assert chains is not None, "skill_locked.png not found"
        height, width = chains.shape[:2]
        x: int = self.card_lefts[pos_index] + self.LOCK_OFFSET[0]
        y: int = self.card_top + self.LOCK_OFFSET[1]
        is_chain = chains[:, :, 3] > 0
        seen = self.screen[y:y + height, x:x + width][is_chain].mean(axis=1)
        if seen.std() == 0:
            return False
        return float(np.corrcoef(seen, chains[:, :, :3][is_chain].mean(axis=1))[0, 1]) >= self.LOCK_THRESHOLD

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

    # The team on the screen before a battle: left edge and size of each card, the co-leader last.
    # How far down the team is depends on the level and the game version
    PREPARE_CARDS: list[tuple[int, int]] = [(27, 140), (185, 125), (320, 125), (455, 125), (590, 125), (735, 140)]
    PREPARE_TEAM_Y: tuple[int, int] = (350, 570)

    def is_card_in_prepared_team(self, pos_index: int, name: str) -> bool:
        """Whether the card is at this position on the screen before a battle."""
        left, size = self.PREPARE_CARDS[pos_index]
        scale = size / self.icon_size
        template = self.template_safezone_cache[self.name_to_id(name)]
        template = cv2.resize(template, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        x = left + round(self.safezone_dx * scale)
        top, bottom = self.PREPARE_TEAM_Y
        area = self.screen[top:bottom, x - 5:x + template.shape[1] + 5]
        return float(cv2.matchTemplate(area, template, cv2.TM_CCOEFF_NORMED).max()) >= self.MATCHING_THRESHOLD

    CHRONO_DIR: str = str(ASSET_DIR)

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
