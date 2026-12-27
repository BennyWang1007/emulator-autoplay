"""Keeps screenshots with private information out of the repository, see tools/censor/README.md."""
import pytest

from tools.censor.censor import FIXTURES, IMAGES, RULES, is_covered


def test_every_screenshot_has_tags():
    assert {path.name for path in FIXTURES.iterdir()} == IMAGES.keys()
    assert {tag for tags in IMAGES.values() for tag in tags} <= RULES.keys()


@pytest.mark.parametrize("name", IMAGES)
def test_screenshot_is_covered(load_image, name):
    assert is_covered(name, load_image(f"tos/{name}"))


def test_notices_a_screenshot_that_is_not_covered(load_image):
    assert not is_covered("raid_home.png", load_image("tos/raid_home.png") // 2)
