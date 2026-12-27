"""Which templates are, and are not, found on real screenshots."""
import pytest

from autoplay.config import PROJECT_ROOT
from autoplay.core.templates import load_templates
from autoplay.core.vision import Vision


@pytest.fixture(scope="module")
def templates():
    return {
        "tos": load_templates(PROJECT_ROOT / "autoplay/games/tos/assets", 0.5),
        "battle_cats": load_templates(PROJECT_ROOT / "autoplay/games/battle_cats/assets", 0.5),
    }


@pytest.mark.parametrize("screenshot, present, absent", [
    ("tos/battle_terry_emilia.png", ["health_bar_icon", "terry_skill", "emilia_skill"],
     ["play_again", "confirm_to_battle", "level_up"]),
    ("tos/battle_end.png", ["play_again", "back_to_menu"],
     ["health_bar_icon", "confirm_to_battle", "stamina_potion_max"]),
    ("tos/no_stamina.png", ["stamina_potion_max", "stamina_potion_100", "stamina_potion_50"],
     ["play_again", "health_bar_icon"]),
    ("tos/confirm_coleader.png", ["confirm_coleader"], ["play_again", "is_empty_coleader_new"]),
    ("tos/confirm_to_battle.png", ["confirm_to_battle", "is_empty_coleader1"], ["confirm_coleader", "play_again"]),
    ("tos/prepare_moriarty.png", ["confirm_to_battle_high"], ["is_empty_coleader1", "play_again"]),
    ("tos/prepare_no_coleader_2024.png", ["is_empty_coleader"], ["coleader_terry", "play_again"]),
    ("battle_cats/energy_menu.png", ["energyA", "energyB", "energyC"], ["re_explore", "pause_button"]),
    ("battle_cats/re_explore.png", ["re_explore"], ["energyA", "explore_result"]),
    ("battle_cats/unable_continue.png", ["unable_continue_recover"], ["pause_button", "start_battle"]),
    ("battle_cats/battle_training.png", ["pause_button"], ["first_finish", "yes_button"]),
])
def test_templates_on_screenshot(load_image, templates, screenshot, present, absent):
    vision = Vision(scale_factor=0.5)
    vision.set_screen(load_image(screenshot))
    game = templates[screenshot.split("/")[0]]
    assert [name for name in present if not vision.find_template_from_screen(game[name])] == []
    assert [name for name in absent if vision.find_template_from_screen(game[name])] == []


def test_found_position_is_the_template_centre(load_image, templates):
    vision = Vision(scale_factor=0.5)
    vision.set_screen(load_image("tos/battle_end.png"))
    assert vision.find_template_from_screen([templates["tos"]["level_up"], templates["tos"]["play_again"]])
    assert vision.last_found_index == 1
    assert vision.get_found_pos_unscaled() == (680 + 60, 1400 + 60)


def test_dimmed_buttons_can_be_ignored(load_image, templates):
    # A window covers the energy drinks, which are darkened but still visible
    energy = templates["battle_cats"]["energyC"]
    vision = Vision(scale_factor=0.5)
    vision.ignore_dimmed = True
    vision.set_screen(load_image("battle_cats/energy_menu.png"))
    assert not vision.find_template_from_screen(energy)
    assert not vision.found
    vision.set_screen(load_image("battle_cats/expedition/exploring.png"))
    assert vision.find_template_from_screen(energy)
