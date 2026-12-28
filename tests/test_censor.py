"""Keeps screenshots with private information out of the repository, see tools/censor/README.md."""
import cv2
import numpy as np
import pytest

from tools.censor.censor import FIXTURES, IMAGES, RULES, SAVE_OPTIONS, is_covered, replace_changed


def test_every_screenshot_has_tags():
    assert {path.name for path in FIXTURES.iterdir()} == IMAGES.keys()
    assert {tag for tags in IMAGES.values() for tag in tags} <= RULES.keys()


@pytest.mark.parametrize("name", IMAGES)
def test_screenshot_is_covered(load_image, name):
    assert is_covered(name, load_image(f"tos/{name}"))


def test_notices_a_screenshot_that_is_not_covered(load_image):
    assert not is_covered("raid_home.png", load_image("tos/raid_home.png") // 2)


def test_replaces_only_images_that_look_different(load_image, tmp_path):
    source, target = tmp_path / "source", tmp_path / "target"
    source.mkdir()
    target.mkdir()
    image = load_image("tos/raid_home.png")
    for name in ("same.png", "changed.png", "new.png"):
        cv2.imwrite(str(source / name), image, SAVE_OPTIONS[".png"])
    cv2.imwrite(str(target / "same.png"), image)
    cv2.imwrite(str(target / "changed.png"), image // 2)
    before = (target / "same.png").read_bytes()

    assert replace_changed(source, target) == ["changed.png", "new.png"]
    assert (target / "same.png").read_bytes() == before
    assert np.array_equal(cv2.imread(str(target / "new.png")), image)
    assert (target / "new.png").stat().st_size < len(before)
