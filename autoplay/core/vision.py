"""Finding templates on a screenshot. Needs no device, so it can be tested with saved images."""
from dataclasses import dataclass

import cv2
from cv2.typing import MatLike

from autoplay.core.geometry import Box
from autoplay.core.logger import Logger
from autoplay.core.templates import Template

MIN_BRIGHTNESS = 0.75       # compared with the template; behind a window it is 0.3 to 0.5


@dataclass(frozen=True)
class Match:
    """A template that was found on the current screenshot, in pixels of the screenshot itself."""
    name: str
    score: float
    x: int
    y: int
    width: int
    height: int


class Vision:
    """Holds the current screenshot and remembers the last match."""

    def __init__(self, scale_factor: float = 0.5, threshold: float = 0.85) -> None:
        self.logger = Logger("autoplay")
        self.threshold: float = threshold
        self.scale_factor: float = scale_factor
        self.loose_area_search: bool = False

        # Set by set_screen; searching before that is a mistake and raises AttributeError
        self.original_screen: MatLike
        self.screen: MatLike
        self.screen_gray: MatLike

        self.found: bool = False
        self.found_pos: tuple[int, int] = (0, 0)
        self.found_size: tuple[int, int] = (0, 0)
        self.last_found_index: int = -1
        self.found_score: float = 0.0
        self.matches: list[Match] = []      # everything found on the current screenshot

        # Matching looks at shapes only, so a button that a window has darkened still matches.
        # When True, templates that are much darker on the screen than in their image are not found
        self.ignore_dimmed: bool = False

    def set_screen(self, image: MatLike) -> None:
        """Use a full-size BGR screenshot for the searches that follow."""
        self.original_screen = image
        self.matches = []
        self.process_screen()

    def process_screen(self) -> None:
        new_width = int(self.original_screen.shape[1] * self.scale_factor)
        new_height = int(self.original_screen.shape[0] * self.scale_factor)
        self.screen = cv2.resize(
            self.original_screen,
            (new_width, new_height),
            interpolation=cv2.INTER_LINEAR,
        )
        self.screen_gray = cv2.cvtColor(self.screen, cv2.COLOR_BGR2GRAY)

    def get_found_pos(self) -> tuple[int, int]:
        return self.found_pos

    def get_found_pos_unscaled(self) -> tuple[int, int]:
        return int(self.found_pos[0] / self.scale_factor), int(self.found_pos[1] / self.scale_factor)

    def find_image_center(self, image: MatLike, templates: MatLike | list[MatLike],
                          scan_area: Box | None = None, init_found: bool = True, rgb: bool = False) -> bool:

        if init_found:
            self.found = False

        if not isinstance(templates, list):
            templates = [templates]

        if scan_area is not None:
            if self.loose_area_search:
                scan_area = scan_area.expand(104, 104)
                scan_area = scan_area.restrict(0, 0, self.original_screen.shape[1], self.original_screen.shape[0])
            scan_area = scan_area.scale(self.scale_factor)
            for template in templates:
                if scan_area.width < template.shape[1] or scan_area.height < template.shape[0]:
                    # print("Invalid scan area: ", f'{scan_area=}', f'{template.shape=}')
                    self.logger.error(f"Invalid scan area: {scan_area=}, {template.shape=}")
                    return False
            image = image[scan_area.y1:scan_area.y2, scan_area.x1:scan_area.x2]
            # print(f"{image.shape=}")
        else:
            scan_area = Box(0, 0, image.shape[1], image.shape[0])

        # show scan area
        # new_image = image.copy()
        # cv2.rectangle(new_image, scan_area.left_up(), scan_area.right_down(), (0, 255, 0), 2)
        # self.show_image(new_image, "scan area")

        # cv2.imshow("image", image)
        # cv2.imshow("template", templates[0])
        # cv2.waitKey(0)

        if rgb:
            for template in templates:
                channels_image = cv2.split(image)
                channels_template = cv2.split(template)
                positions = []

                for img_ch, tmpl_ch in zip(channels_image, channels_template):
                    if not self.find_image_center(img_ch, tmpl_ch, init_found=False):
                        return False
                    positions.append(self.found_pos)

                self.found = True
                self.found_pos = (
                    sum(pos[0] for pos in positions) // 3 + scan_area.x1,
                    sum(pos[1] for pos in positions) // 3 + scan_area.y1
                )
                self.found_size = template.shape[1], template.shape[0]
                # print(f"found at {self.found_pos} with template shape {template.shape}")
                return True
            return False

        # gray scale
        for template in templates:
            result = cv2.matchTemplate(image, template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            # print(f"{max_val=}")
            if max_val > self.threshold:
                self.found = True
                self.found_score = max_val
                self.found_pos = (
                    max_loc[0] + template.shape[1] // 2 + scan_area.x1,
                    max_loc[1] + template.shape[0] // 2 + scan_area.y1
                )
                self.found_size = template.shape[1], template.shape[0]
                # print(f"found at {self.found_pos} with template shape {template.shape}")

                return True
        return False

    def find_image_center_from_screen(self, template: MatLike | list[MatLike],
                                      scan_area: Box | None = None, rgb: bool = False) -> bool:
        return self.find_image_center(
            self.screen if rgb else self.screen_gray, template,
            scan_area=scan_area, init_found=True, rgb=rgb
        )

    def find_template_from_screen(self, template: Template | list[Template]) -> bool:
        """
        Return True if found, False otherwise.\n
        Store the index of the found template to self.last_found_index
        """
        templates = template if isinstance(template, list) else [template]
        for i, t in enumerate(templates):
            if self.find_image_center_from_screen(t.template, scan_area=t.scan_area, rgb=t.rgb):
                if self.ignore_dimmed and self._is_dimmed(t):
                    self.found = False
                    continue
                self.last_found_index = i
                self._remember_match(t)
                self.on_template_found(t)
                return True
        return False

    def _remember_match(self, template: Template) -> None:
        width, height = (round(size / self.scale_factor) for size in (template.width, template.height))
        x, y = self.get_found_pos_unscaled()
        self.matches.append(Match(template.name or template.path, round(self.found_score, 3),
                                  x - width // 2, y - height // 2, width, height))

    def _is_dimmed(self, template: Template) -> bool:
        """Whether the template just found is much darker than its image."""
        x = max(0, self.found_pos[0] - template.width // 2)
        y = max(0, self.found_pos[1] - template.height // 2)
        screen = self.screen if template.rgb else self.screen_gray
        area = screen[y:y + template.height, x:x + template.width]
        return bool(area.mean() < MIN_BRIGHTNESS * template.template.mean())

    def on_template_found(self, template: Template) -> None:
        """Called with each template that is found; subclasses may override it."""
