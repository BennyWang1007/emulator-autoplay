"""What differs between levels and teams; one TOML file each in profiles/."""
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

from autoplay.games.tos import PROFILE_DIR


# What the co-leader list can be filtered by; each has a template "filter_<name>"
COLEADER_FILTERS = ("water", "fire", "earth", "light", "dark",
                    "god", "demon", "human", "beast", "dragon", "elf", "machine")
RUNES = ("water", "fire", "earth", "light", "dark", "heart")


@dataclass(frozen=True)
class Skill:
    """One step in a battle: using the skill of a card, or moving runes to end the turn."""
    card: str = ""      # a name in CardScreenAnalyzer.NAME_TO_ID
    # Instead of a card: rune positions (column, row) to drag through
    move: tuple[tuple[int, int], ...] = ()
    # Position in the team, 0 is the leader. Leave out to find the card wherever it is
    slot: int | None = None
    # Without slot: which one to use when the team has several of this card, counted from the left
    copy: int = 1
    # Which box to pick when tapping the card opens a menu; leave out if the skill starts at once.
    #   two skills:              "top" is skill 1, "bottom" is skill 2
    #   combo skill (組合技):    it is put above the skills of the card itself, so "top" is the combo skill.
    #                            With one own skill that is "bottom"; with two they are "middle" and "bottom"
    choose: str = ""
    # What comes after the skill, if it asks for something. How many runes it wants is seen on the screen
    #   tap_runes (技能-點擊符石):       runes on the board to tap, as positions (column, row)
    #   element_circle (技能-元素法陣):  runes to pick in the circle of six, see RUNES
    #   taps:                            any other screen positions to tap
    tap_runes: tuple[tuple[int, int], ...] = ()
    element_circle: tuple[str, ...] = ()
    taps: tuple[tuple[int, int], ...] = ()
    wait: float = 1.0   # seconds for the skill animation
    # A skill without a menu is tapped until its card is no longer ready. Set this for a skill that
    # stays on until tapped again: it is then tapped until the card shows crossed swords
    toggle: bool = False

    def __post_init__(self) -> None:
        if self.choose not in ("", "top", "middle", "bottom"):
            raise ValueError(f'{self.card}: choose must be "top", "middle" or "bottom", not {self.choose!r}')
        if unknown := set(self.element_circle) - set(RUNES):
            raise ValueError(f"{self.card}: unknown rune in element_circle: {', '.join(sorted(unknown))}")
        if not all(0 <= column < 6 and 0 <= row < 5 for column, row in self.tap_runes):
            raise ValueError(f"{self.card}: tap_runes needs a column from 0 to 5 and a row from 0 to 4")
        if bool(self.tap_runes) + bool(self.element_circle) + bool(self.taps) > 1:
            raise ValueError(f"{self.card}: only one of tap_runes, element_circle and taps can follow a skill")
        if bool(self.card) == bool(self.move):
            raise ValueError("A skill needs either a card or a move")


@dataclass(frozen=True)
class Profile:
    name: str
    coleader: str       # a name in CardScreenAnalyzer.NAME_TO_ID
    # Checked before a battle, together with the cards of the skills; leave out if any leader will do
    leader: str = ""
    # Attribute and race to filter the list by when the co-leader is not on it, see COLEADER_FILTERS
    coleader_filter: tuple[str, ...] = ()
    # Used one after another, starting over after the last. Each waits until its card is ready.
    skills: tuple[Skill, ...] = ()
    # Used while an enemy locks the skills (技能束縛), again and again until they are free. It needs a slot,
    # because the card cannot be recognised behind the chains
    unlock: Skill | None = None
    max_plays: int = 100
    max_potions: int = 20
    # Template names, most preferred first
    potions: tuple[str, ...] = ("stamina_potion_100", "stamina_potion_50", "stamina_potion_max")
    battle_start_wait: float = 5.0

    # ---- Raids only ----
    # Rune positions (column, row) to drag through on every turn
    rune_move: tuple[tuple[int, int], ...] = ()
    # Templates of the level to enter from the map
    level_names: tuple[str, ...] = ()
    # Drag the chrono icon from the board to the leader before using skills
    chrono_to_leader: bool = False
    # Show the emulator and pause when the next skill stays unavailable
    pause_when_stuck: bool = False

    def __post_init__(self) -> None:
        if unknown := set(self.coleader_filter) - set(COLEADER_FILTERS):
            raise ValueError(f"unknown coleader_filter {', '.join(sorted(unknown))}")
        if self.unlock and (not self.unlock.card or self.unlock.slot is None):
            raise ValueError("unlock needs a card and a slot")


def available_profiles() -> list[str]:
    return sorted(path.stem for path in PROFILE_DIR.glob("*.toml"))


def _to_tuples(value):
    return tuple(map(_to_tuples, value)) if isinstance(value, list) else value


def _build(cls, data: dict, where: str):
    if unknown := data.keys() - {field.name for field in fields(cls)}:
        raise ValueError(f"{where}: unknown setting {', '.join(sorted(unknown))}")
    return cls(**{key: _to_tuples(value) for key, value in data.items()})


def load_profile(name: str, directory: Path = PROFILE_DIR) -> Profile:
    path = directory / f"{name}.toml"
    if not path.is_file():
        raise ValueError(f"No profile {name!r}. Available: {', '.join(available_profiles())}")
    with path.open("rb") as f:
        data = tomllib.load(f)
    data["skills"] = [_build(Skill, skill, str(path)) for skill in data.get("skills", ())]
    if "unlock" in data:
        data["unlock"] = _build(Skill, data["unlock"], str(path))
    return _build(Profile, {"name": name, **data}, str(path))
