"""What differs between levels and teams; one TOML file each in profiles/."""
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path

from autoplay.games.tos import PROFILE_DIR


@dataclass(frozen=True)
class Skill:
    slot: int           # position in the team, 0 is the leader
    card: str           # a name in CardScreenAnalyzer.NAME_TO_ID
    wait: float = 1.0   # seconds for the skill animation


@dataclass(frozen=True)
class Profile:
    name: str
    coleader: str
    max_plays: int
    max_potions: int
    # Template names, most preferred first
    potions: tuple[str, ...]
    skills: tuple[Skill, ...] = ()
    # False: use each skill once per battle, in order. True: use any skill whenever it is ready
    repeat_skills: bool = False
    # Rune positions (column, row) to drag through on every turn
    rune_move: tuple[tuple[int, int], ...] = ()
    # Templates of the level to enter from the map
    level_names: tuple[str, ...] = ()
    battle_start_wait: float = 5.0


def available_profiles() -> list[str]:
    return sorted(path.stem for path in PROFILE_DIR.glob("*.toml"))


def load_profile(name: str, directory: Path = PROFILE_DIR) -> Profile:
    path = directory / f"{name}.toml"
    if not path.is_file():
        raise ValueError(f"No profile {name!r}. Available: {', '.join(available_profiles())}")
    with path.open("rb") as f:
        data = tomllib.load(f)
    if unknown := data.keys() - {field.name for field in fields(Profile)}:
        raise ValueError(f"{path}: unknown setting {', '.join(sorted(unknown))}")
    data["skills"] = tuple(Skill(**skill) for skill in data.get("skills", ()))
    data["rune_move"] = tuple(tuple(position) for position in data.get("rune_move", ()))
    for key in ("potions", "level_names"):
        data[key] = tuple(data.get(key, ()))
    return Profile(name=name, **data)
