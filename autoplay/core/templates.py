"""Template images, and the ``templates.toml`` files that describe them.

Each game keeps its images next to a ``templates.toml``::

    resolution = [900, 1600]            # screen the images were captured on

    [templates.play_again]              # image defaults to play_again.png
    position = [680, 1400]              # top-left corner where it was captured

    [templates.stamina_potion_max]
    position = [160, 792]
    search = "column"

    [templates.play_btn]
    images = "play_btn*.png"            # several images, loaded as a list

The image size is read from the image. ``search`` says where to look:

- left out: exactly at ``position``, or the whole screen when there is no position
- ``"full"``: the whole screen
- ``"row"`` / ``"column"``: the full width / height of the screen through ``position``
- ``{ pad = 60 }``: ``position`` with 60 extra pixels on each side
- ``{ box = [x, y, width, height] }``: a fixed area
"""
import tomllib
from pathlib import Path

import cv2
import numpy as np
from cv2.typing import MatLike

from autoplay.core.geometry import Box

MANIFEST_NAME = "templates.toml"


def read_image(path: str | Path, flags: int = cv2.IMREAD_COLOR) -> MatLike:
    """Like cv2.imread, but handles non-ASCII paths and raises when the image is unreadable."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found")
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), flags)
    if image is None:
        raise ValueError(f"{path} is not a readable image")
    return image


class Template:
    def __init__(
        self, path_or_img: str | MatLike, scan_area: Box | None = None,
        name: str | None = None, scale_factor: float = 1.0, rgb: bool = False
    ) -> None:
        self.rgb = rgb
        self.scale_factor = scale_factor
        if isinstance(path_or_img, str):
            self.template: MatLike = read_image(path_or_img)
            self.path = path_or_img
        else:
            self.template = path_or_img
            self.path = name if name else "unknown"
        self.scan_area = scan_area
        self.name = name
        # to gray scale
        if not rgb:
            self.template = cv2.cvtColor(self.template, cv2.COLOR_BGR2GRAY)
        # scale
        if scale_factor != 1.0:
            new_width = int(self.template.shape[1] * scale_factor)
            new_height = int(self.template.shape[0] * scale_factor)
            self.template = cv2.resize(
                self.template,
                (new_width, new_height),
                interpolation=cv2.INTER_LINEAR,
            )
        self.width, self.height = self.template.shape[1], self.template.shape[0]

    def __repr__(self) -> str:
        return f"Template({self.path})"

    def __str__(self) -> str:
        return self.path


class TemplateManifest:
    """The contents of a ``templates.toml`` file."""

    ENTRY_KEYS = {"image", "images", "position", "search", "rgb"}

    def __init__(self, asset_dir: str | Path) -> None:
        self.asset_dir = Path(asset_dir)
        self.path = self.asset_dir / MANIFEST_NAME
        with self.path.open("rb") as f:
            data = tomllib.load(f)
        self._reject_unknown("top level", data, {"resolution", "rescale", "templates"})
        self.resolution: tuple[int, int] = tuple(data["resolution"])
        self.entries: dict[str, dict] = data["templates"]
        for name, entry in self.entries.items():
            self._reject_unknown(name, entry, self.ENTRY_KEYS)
            if "image" in entry and "images" in entry:
                raise ValueError(f"{self.path}: {name} has both image and images")

        # Images captured on a screen of another size
        rescale = data.get("rescale", {})
        self._reject_unknown("rescale", rescale, {"from", "images"})
        self.rescale_from: tuple[int, int] | None = tuple(rescale["from"]) if rescale else None
        self.rescale_images: set[str] = set(rescale.get("images", ()))

    def _reject_unknown(self, where: str, table: dict, allowed: set[str]) -> None:
        if unknown := table.keys() - allowed:
            raise ValueError(f"{self.path}: unknown key in {where}: {', '.join(sorted(unknown))}")

    def image_paths(self, name: str) -> list[Path]:
        entry = self.entries[name]
        images = entry.get("images", entry.get("image", f"{name}.png"))
        if isinstance(images, list):
            return [self.asset_dir / image for image in images]
        if "*" in images:
            paths = sorted(self.asset_dir.glob(images))
            if not paths:
                raise FileNotFoundError(f"{self.path}: no image matches {images} for {name}")
            return paths
        return [self.asset_dir / images]

    def scan_area(self, name: str, width: int, height: int) -> Box | None:
        """Where to look for an image of the given size; None means the whole screen."""
        entry = self.entries[name]
        position = entry.get("position")
        search = entry.get("search", "exact" if position else "full")
        screen_width, screen_height = self.resolution

        if search == "full":
            return None
        if isinstance(search, dict) and search.keys() == {"box"}:
            left, top, box_width, box_height = search["box"]
            return Box(left, top, box_width, box_height, width_height=True)
        if position is None:
            raise ValueError(f"{self.path}: {name} needs a position for search = {search!r}")

        x, y = position
        if search == "exact":
            return Box(x, y, width, height, width_height=True)
        if search == "row":
            return Box(0, y, screen_width, height, width_height=True)
        if search == "column":
            return Box(x, 0, width, screen_height, width_height=True)
        if isinstance(search, dict) and search.keys() == {"pad"}:
            pad = search["pad"]
            return Box(x, y, width, height, width_height=True).expand(pad, pad).restrict(
                0, 0, screen_width, screen_height
            )
        raise ValueError(f"{self.path}: {name} has an invalid search: {search!r}")

    def _load_image(self, path: Path) -> MatLike:
        image = read_image(path)
        if self.rescale_from and path.name in self.rescale_images:
            height, width = image.shape[:2]
            size = (width * self.resolution[0] // self.rescale_from[0],
                    height * self.resolution[1] // self.rescale_from[1])
            image = cv2.resize(image, size, interpolation=cv2.INTER_LINEAR)
        return image

    def load(self, name: str, scale_factor: float) -> Template | list[Template]:
        """Load an entry: a list of templates if it uses ``images``, otherwise a single one."""
        entry = self.entries[name]
        is_list = "images" in entry
        templates = []
        for path in self.image_paths(name):
            image = self._load_image(path)
            area = self.scan_area(name, image.shape[1], image.shape[0])
            template = Template(image, area, path.stem if is_list else name, scale_factor, entry.get("rgb", False))
            template.path = str(path)
            templates.append(template)
        return templates if is_list else templates[0]

    def load_all(self, scale_factor: float) -> dict[str, Template | list[Template]]:
        return {name: self.load(name, scale_factor) for name in self.entries}


def load_templates(asset_dir: str | Path, scale_factor: float) -> dict[str, Template | list[Template]]:
    return TemplateManifest(asset_dir).load_all(scale_factor)
