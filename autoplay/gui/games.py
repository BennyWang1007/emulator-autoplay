"""The games that the page can run: what to choose, how to start it, and what its rules are called.

To add a game, write a class like these and put it in GAMES. If its farm has them, the page also shows
needs_user, missing, lost, potions_used and next_skill; only plays, runner and tool are required.
"""
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from typing import Any, ClassVar

from autoplay.games.thunder_fighter import farm as thunder
from autoplay.games.tos.analyzer import CardScreenAnalyzer
from autoplay.games.tos.farm import Farm as TosFarm
from autoplay.games.tos.profile import Profile, available_profiles, load_profile
from autoplay.gui import labels

Sleep = Callable[[float], None]


class Game:
    key: ClassVar[str]
    label: ClassVar[str]
    choice_label: ClassVar[str]             # what the user chooses: a profile, a stage, ...
    stages: ClassVar[dict[str, str]]        # parts of a play
    rules: ClassVar[dict[str, tuple[str, str]]]
    stops: ClassVar[dict[str, str]]         # how a stop reason begins, and what to tell the user
    notes: ClassVar[tuple[str, ...]] = ()   # what to know before starting
    min_plays: ClassVar[int] = 1            # 0 when it can go on without a limit
    has_potions: ClassVar[bool] = False

    def choices(self) -> list[str]:
        raise NotImplementedError

    def load(self, choice: str) -> Any:
        """The settings of a choice: a frozen dataclass with name and max_plays, and max_potions if it has potions."""
        raise NotImplementedError

    def describe(self, settings: Any) -> dict:
        return asdict(settings)

    def create_farm(self, tool: Any, settings: Any, sleep: Sleep) -> Any:
        raise NotImplementedError

    def set_limits(self, farm: Any, settings: Any) -> None:
        """Pass on limits that changed while the farm runs."""
        raise NotImplementedError


class TowerOfSaviors(Game):
    key = "tos"
    label = "神魔之塔"
    choice_label = "設定檔"
    stages = labels.STAGES
    rules = labels.RULES
    stops = labels.STOPS
    has_potions = True

    def choices(self) -> list[str]:
        return available_profiles()

    def load(self, choice: str) -> Profile:
        return load_profile(choice)

    def describe(self, settings: Profile) -> dict:
        names = {settings.leader, settings.coleader, *(skill.card for skill in settings.skills)}
        if settings.unlock:
            names.add(settings.unlock.card)
        return {**asdict(settings), "cards": {name: CardScreenAnalyzer.NAME_TO_ID[name] for name in names if name}}

    def create_farm(self, tool: Any, settings: Profile, sleep: Sleep) -> TosFarm:
        return TosFarm(tool, settings, sleep=sleep)

    def set_limits(self, farm: TosFarm, settings: Profile) -> None:
        farm.profile = settings


@dataclass(frozen=True)
class StageRun:
    name: str
    stage: int
    max_plays: int = 0


class ThunderFighter(Game):
    key = "thunder"
    label = "雷霆戰機"
    choice_label = "關卡"
    stages = labels.THUNDER_STAGES
    rules = labels.THUNDER_RULES
    stops = labels.THUNDER_STOPS
    notes = labels.THUNDER_NOTES
    min_plays = 0

    def choices(self) -> list[str]:
        return [f"第 {stage} 關" for stage in thunder.available_stages()]

    def load(self, choice: str) -> StageRun:
        match = re.search(r"\d+", choice)
        assert match
        return StageRun(choice, int(match[0]))

    def create_farm(self, tool: Any, settings: StageRun, sleep: Sleep) -> thunder.Farm:
        return thunder.Farm(tool, settings.stage, settings.max_plays, sleep=sleep)

    def set_limits(self, farm: thunder.Farm, settings: StageRun) -> None:
        farm.max_plays = settings.max_plays


GAMES: dict[str, Game] = {game.key: game for game in (TowerOfSaviors(), ThunderFighter())}


def with_limits(settings: Any, max_plays: int | None, max_potions: int | None) -> Any:
    """The same settings with other limits; None, or a limit that the game does not have, changes nothing."""
    limits = {"max_plays": max_plays, "max_potions": max_potions}
    return replace(settings, **{name: value for name, value in limits.items()
                                if value is not None and hasattr(settings, name)})
