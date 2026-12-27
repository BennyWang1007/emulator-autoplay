"""What differs between levels and teams; one TOML file each in profiles/."""
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

from autoplay.games.tos import PROFILE_DIR


# What the co-leader list can be filtered by; each has a template "filter_<name>"
COLEADER_FILTERS = ("water", "fire", "earth", "light", "dark",
                    "god", "demon", "human", "beast", "dragon", "elf", "machine")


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
    #   double skill:    "top" is skill 1, "bottom" is skill 2
    #   combined skill:  "top" is the combined skill, "bottom" is skill 1
    choose: str = ""
    # Screen positions to tap afterwards, for skills that ask to pick runes
    taps: tuple[tuple[int, int], ...] = ()
    wait: float = 1.0   # seconds for the skill animation
    # A skill without a menu is tapped until its card is no longer ready. Set this for a skill that
    # stays on until tapped again: it is then tapped until the card shows crossed swords
    toggle: bool = False

    def __post_init__(self) -> None:
        if self.choose not in ("", "top", "bottom"):
            raise ValueError(f'{self.card}: choose must be "top" or "bottom", not {self.choose!r}')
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
