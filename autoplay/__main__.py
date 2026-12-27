"""Command line entry point.

    python -m autoplay tos                              list the profiles
    python -m autoplay tos 刷關_terry --max-plays 50
    python -m autoplay cats battle                      F7: deploying cats on / off
    python -m autoplay cats expedition
    python -m autoplay cats team [screenshot.png]       show the cats, their forms and prices
"""
import argparse
from dataclasses import replace

# The games are imported when needed: they load images and the adb libraries


def run_tos(args: argparse.Namespace) -> None:
    from autoplay.games.tos.profile import available_profiles, load_profile
    if args.profile is None:
        print("\n".join(available_profiles()))
        return
    try:
        profile = load_profile(args.profile)
    except ValueError as error:
        raise SystemExit(str(error))
    overrides = {"max_plays": args.max_plays, "max_potions": args.max_potions}
    profile = replace(profile, **{key: value for key, value in overrides.items() if value is not None})

    from autoplay.core.script_tool import ScriptTool
    from autoplay.games.tos.farm import Farm
    print("F8: pause / resume, F9: exit")
    Farm(ScriptTool(scale_factor=0.5), profile).run()


def run_cats(args: argparse.Namespace) -> None:
    if args.mode == "team":
        show_team(args.screenshot)
        return
    from autoplay.core.script_tool import ScriptTool
    tool = ScriptTool(scale_factor=0.5)
    print("F8: pause / resume, F9: exit")
    if args.mode == "battle":
        from autoplay.games.battle_cats.battle import Battle
        print("F7: deploying cats on / off")
        Battle(tool, args.priority).run()
    else:
        from autoplay.games.battle_cats.expedition import create_expedition
        create_expedition(tool).run()


def show_team(screenshot: str | None) -> None:
    from autoplay.core.templates import read_image
    from autoplay.games.battle_cats.battle import identify_team
    from autoplay.games.battle_cats.reader import read_money, read_slots
    if screenshot:
        screen = read_image(screenshot)
    else:
        from autoplay.core.device import DeviceShell, choose_adb_device
        from autoplay.core.logger import Logger
        screen = DeviceShell(choose_adb_device().serial, Logger("autoplay")).screencap()
    money = read_money(screen)
    print("Money: " + ("not visible" if money is None else f"{money[0]} / {money[1]}"))
    for index, (unit, slot) in enumerate(zip(identify_team(screen), read_slots(screen))):
        price = "cooling down" if slot.cooling_down else slot.price or "-"
        print(f"{index}: {unit or '-'}  {price}")


def parse_priority(text: str) -> tuple[int, ...]:
    slots = tuple(map(int, text.split(",")))
    if len(set(slots)) != len(slots) or not set(slots) <= set(range(10)):
        raise ValueError
    return slots


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="autoplay", description="Play mobile games in an emulator.")
    games = parser.add_subparsers(dest="game", required=True)

    tos = games.add_parser("tos", help="Tower of Saviors")
    tos.add_argument("profile", nargs="?", help="level and team; leave out to list them")
    tos.add_argument("--max-plays", type=int, help="override the profile")
    tos.add_argument("--max-potions", type=int, help="override the profile")
    tos.set_defaults(run=run_tos)

    cats = games.add_parser("cats", help="The Battle Cats")
    modes = cats.add_subparsers(dest="mode", required=True)
    battle = modes.add_parser("battle", help="play levels")
    battle.add_argument("--priority", type=parse_priority, default="1,3,8,5,6,7,9,2,0,4",
                        help="slots to deploy, most important first; 0-4 upper row, 5-9 lower row (%(default)s)")
    modes.add_parser("expedition", help="keep the Gamatoto expedition going")
    team = modes.add_parser("team", help="show the cats, their forms and prices")
    team.add_argument("screenshot", nargs="?", help="an image; leave out to look at the emulator")
    cats.set_defaults(run=run_cats)

    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
