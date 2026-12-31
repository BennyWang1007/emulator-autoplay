"""The games that the page can run: what to choose, how to start it, and what its rules are called.

To add a game, write a class like these and put it in GAMES. If its farm has them, the page also shows
needs_user, missing, lost, potions_used and next_skill; only plays, runner and tool are required.
"""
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
    hint: ClassVar[str] = ""                # what to do before starting
    options: ClassVar[dict[str, str]] = {}  # settings that are on or off, and their labels
    options_label: ClassVar[str] = ""
    levels: ClassVar[tuple[int, int] | None] = None     # first and last, when the user also enters a number
    level_label: ClassVar[str] = ""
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

    def update(self, farm: Any, settings: Any) -> None:
        """Pass on limits and options that changed while the farm runs."""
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

    def update(self, farm: TosFarm, settings: Profile) -> None:
        farm.profile = settings


DEFAULT_LEVEL = 55      # the last one that can be played without a limit; even ones only a few times a day


@dataclass(frozen=True)
class StageRun:
    name: str
    level: int
    max_plays: int = 0
    use_ads: bool = False
    use_diamonds: bool = False

    @property
    def title(self) -> str:
        """For the report of a run."""
        return f"{self.name} 第 {self.level} 關"


class ThunderFighter(Game):
    key = "thunder"
    label = "雷霆戰機"
    choice_label = "模式"
    stages = labels.THUNDER_STAGES
    rules = labels.THUNDER_RULES
    stops = labels.THUNDER_STOPS
    hint = "先停在關卡地圖"
    options = labels.THUNDER_OPTIONS
    options_label = "恢復體力"
    min_plays = 0
    levels = (min(thunder.available_stages()), max(thunder.available_stages()))
    level_label = "第幾關"

    def choices(self) -> list[str]:
        return ["闖關模式"]

    def load(self, choice: str) -> StageRun:
        return StageRun(choice, DEFAULT_LEVEL)

    def create_farm(self, tool: Any, settings: StageRun, sleep: Sleep) -> thunder.Farm:
        return thunder.Farm(tool, settings.level, settings.max_plays, sleep=sleep,
                            use_ads=settings.use_ads, use_diamonds=settings.use_diamonds)

    def update(self, farm: thunder.Farm, settings: StageRun) -> None:
        farm.max_plays = settings.max_plays
        farm.use_ads, farm.use_diamonds = settings.use_ads, settings.use_diamonds


GAMES: dict[str, Game] = {game.key: game for game in (TowerOfSaviors(), ThunderFighter())}


def with_changes(settings: Any, changes: dict[str, Any]) -> Any:
    """The same settings with other values; None, or something that the game does not have, changes nothing."""
    return replace(settings, **{name: value for name, value in changes.items()
                                if value is not None and hasattr(settings, name)})
