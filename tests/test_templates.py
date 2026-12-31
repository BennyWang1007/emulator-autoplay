import cv2
import numpy as np
import pytest

from autoplay.config import PROJECT_ROOT
from autoplay.core.templates import MANIFEST_NAME, TemplateManifest

MANIFESTS = sorted(PROJECT_ROOT.glob(f"autoplay/games/*/assets/{MANIFEST_NAME}"))
SCALE_FACTORS = [0.5, 1.0]


@pytest.mark.parametrize("path", MANIFESTS, ids=lambda path: path.parent.relative_to(PROJECT_ROOT).as_posix())
class TestProjectManifests:
    def test_images_fit_inside_their_scan_area_and_the_screen(self, path):
        manifest = TemplateManifest(path.parent)
        width, height = manifest.resolution
        for name in manifest.entries:
            for scale_factor in SCALE_FACTORS:
                loaded = manifest.load(name, scale_factor)
                for template in loaded if isinstance(loaded, list) else [loaded]:
                    area = template.scan_area
                    if area is None:
                        area_size = int(width * scale_factor), int(height * scale_factor)
                    else:
                        assert 0 <= area.x1 and area.x2 <= width, f"{template} is off screen: {area}"
                        assert 0 <= area.y1 and area.y2 <= height, f"{template} is off screen: {area}"
                        scaled = area.scale(scale_factor)
                        area_size = scaled.width, scaled.height
                    assert template.width <= area_size[0], f"{template} is wider than its scan area"
                    assert template.height <= area_size[1], f"{template} is taller than its scan area"

    def test_rescaled_images_exist(self, path):
        manifest = TemplateManifest(path.parent)
        missing = [image for image in manifest.rescale_images if not (path.parent / image).is_file()]
        assert not missing


def test_every_game_manifest_is_checked():
    assert {path.parent.relative_to(PROJECT_ROOT).as_posix() for path in MANIFESTS} == {
        "autoplay/games/battle_cats/assets", "autoplay/games/candy_crush/assets", "autoplay/games/tos/assets", "autoplay/games/thunder_fighter/assets",
    }


@pytest.fixture
def make_manifest(tmp_path):
    def make(text: str) -> TemplateManifest:
        for name in ("button.png", "button2.png", "button10.png", "按鈕.png"):
            _, data = cv2.imencode(".png", np.random.default_rng(0).integers(0, 255, (20, 40, 3), np.uint8))
            (tmp_path / name).write_bytes(data.tobytes())
        (tmp_path / MANIFEST_NAME).write_text(f"resolution = [900, 1600]\n{text}", encoding="utf-8")
        return TemplateManifest(tmp_path)
    return make


@pytest.mark.parametrize("entry, expected", [
    ("position = [100, 200]", (100, 200, 140, 220)),
    ('position = [100, 200]\nsearch = "row"', (0, 200, 900, 220)),
    ('position = [100, 200]\nsearch = "column"', (100, 0, 140, 1600)),
    ("position = [100, 200]\nsearch = { pad = 10 }", (90, 190, 150, 230)),
    ("position = [5, 1575]\nsearch = { pad = 10 }", (0, 1565, 55, 1600)),
    ("search = { box = [1, 2, 300, 400] }", (1, 2, 301, 402)),
    ('position = [100, 200]\nsearch = "full"', None),
    ("", None),
])
def test_scan_area(make_manifest, entry, expected):
    area = make_manifest(f"[templates.button]\n{entry}").load("button", 0.5).scan_area
    assert (area and (area.x1, area.y1, area.x2, area.y2)) == expected


def test_image_group_loads_as_a_list(make_manifest):
    templates = make_manifest('[templates.any]\nimages = "button*.png"').load("any", 1.0)
    assert [template.name for template in templates] == ["button", "button10", "button2"]


def test_rescale_only_affects_listed_images(make_manifest):
    manifest = make_manifest(
        '[rescale]\nfrom = [450, 800]\nimages = ["button.png"]\n[templates.any]\nimages = "button*.png"'
    )
    assert [template.width for template in manifest.load("any", 1.0)] == [80, 40, 40]


def test_non_ascii_image_name(make_manifest):
    assert make_manifest('[templates.button]\nimage = "按鈕.png"').load("button", 1.0).width == 40


@pytest.mark.parametrize("text, message", [
    ("[templates.button]\npostion = [1, 2]", "unknown key"),
    ('[templates.button]\nsearch = "row"', "needs a position"),
    ('[templates.button]\nposition = [1, 2]\nsearch = "diagonal"', "invalid search"),
])
def test_mistakes_are_reported(make_manifest, text, message):
    with pytest.raises(ValueError, match=message):
        make_manifest(text).load("button", 1.0)


def test_missing_image_is_reported(make_manifest):
    with pytest.raises(FileNotFoundError):
        make_manifest("[templates.typo]").load("typo", 1.0)
