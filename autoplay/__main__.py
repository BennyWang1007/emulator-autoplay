"""Command line entry point.

    python -m autoplay tos                              list the profiles
    python -m autoplay tos 刷關_terry --max-plays 50
"""
import argparse
from dataclasses import replace

from autoplay.games.tos.profile import available_profiles, load_profile


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="autoplay", description="Play mobile games in an emulator.")
    games = parser.add_subparsers(dest="game", required=True)
    tos = games.add_parser("tos", help="Tower of Saviors")
    tos.add_argument("profile", nargs="?", help="level and team; leave out to list them")
    tos.add_argument("--max-plays", type=int, help="override the profile")
    tos.add_argument("--max-potions", type=int, help="override the profile")
    args = parser.parse_args(argv)

    if args.profile is None:
        print("\n".join(available_profiles()))
        return
    try:
        profile = load_profile(args.profile)
    except ValueError as error:
        parser.error(str(error))
    overrides = {"max_plays": args.max_plays, "max_potions": args.max_potions}
    profile = replace(profile, **{key: value for key, value in overrides.items() if value is not None})

    # Imported late: these load the image and adb libraries
    from autoplay.core.script_tool import ScriptTool
    from autoplay.games.tos.farm import Farm
    print("F8: pause / resume, F9: exit")
    Farm(ScriptTool(scale_factor=0.5), profile).run()


if __name__ == "__main__":
    main()
