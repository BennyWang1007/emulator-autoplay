"""Command line entry point.

    python -m autoplay tos                              list the profiles
    python -m autoplay tos 刷關_terry --max-plays 50
    python -m autoplay tos --team [screenshot.png]      show who is in the team during a battle
    python -m autoplay gui                              run Tower of Saviors or Thunder Fighter from a window
    python -m autoplay cats battle                      F7: deploying cats on / off, F10: Catamin A on / off
    python -m autoplay cats expedition
    python -m autoplay cats team [screenshot.png]       show the cats, their forms and prices
    python -m autoplay thunder --stage 39 --max-plays 25
    python -m autoplay candy play
    python -m autoplay candy board [screenshot.png]     show the board and the next move
"""
import argparse
from collections import Counter
from dataclasses import replace

# The games are imported when needed: they load images and the adb libraries


def run_tos(args: argparse.Namespace) -> None:
    if args.team is not None:
        show_tos_team(args.team or None)
        return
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


def show_tos_team(screenshot: str | None) -> None:
    import json

    from autoplay.games.tos.analyzer import CardScreenAnalyzer
    from autoplay.games.tos.card_names import CARD_NAMES
    names = json.loads(CARD_NAMES.read_text(encoding="utf-8"))
    analyzer = CardScreenAnalyzer((900, 1600), dont_load_templates=True)
    analyzer.load_all_card_safezone_templates()
    # Lights and hearts may cover a card for a moment, so go by what most screenshots of the emulator show
    looks = []
    for _ in range(1 if screenshot else 5):
        analyzer.set_screen(load_screen(screenshot))
        looks.append(analyzer.get_member_ids_and_avails())
    # A card over several positions is listed once for each of them
    for index, seen in enumerate(zip(*looks)):
        card_id, ready = Counter([look for look in seen if look[0] != -1] or [(-1, False)]).most_common(1)[0][0]
        print(f"{index}: " + ("-" if card_id == -1 else f"{card_id} {names.get(str(card_id), '(no name)')}{'' if ready else ', not ready'}"))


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
        print(f"F10: use Catamin A (喵力達A) on / off, now {'on' if args.use_catamin else 'off'}")
        Battle(tool, args.priority, args.use_catamin).run()
    else:
        from autoplay.games.battle_cats.expedition import create_expedition
        create_expedition(tool).run()


def show_team(screenshot: str | None) -> None:
    from autoplay.games.battle_cats.battle import identify_team
    from autoplay.games.battle_cats.reader import read_money, read_slots
    screen = load_screen(screenshot)
    money = read_money(screen)
    print("Money: " + ("not visible" if money is None else f"{money[0]} / {money[1]}"))
    for index, (unit, slot) in enumerate(zip(identify_team(screen), read_slots(screen))):
        price = f"cooling down {slot.cooldown}%" if slot.cooling_down else slot.price or "-"
        if slot.summonable:
            price = f"{price}, spirit can be summoned"
        print(f"{index}: {unit or '-'}  {price}")


def run_candy(args: argparse.Namespace) -> None:
    if args.mode == "board":
        show_board(args.screenshot)
        return
    from autoplay.config import PROJECT_ROOT
    from autoplay.core.script_tool import ScriptTool
    from autoplay.games.candy_crush.play import CandyCrush
    tool = ScriptTool(scale_factor=0.5)
    tool.set_template_logging(True, str(PROJECT_ROOT / "candy_crush_adb.log"))
    print("F8: pause / resume, F9: exit")
    CandyCrush(tool).run()


def run_thunder(args: argparse.Namespace) -> None:
    from autoplay.core.script_tool import ScriptTool
    from autoplay.games.thunder_fighter.farm import Farm
    print("F8: pause / resume, F9: exit")
    try:
        farm = Farm(ScriptTool(scale_factor=0.5), args.stage, args.max_plays,
                    use_ads=args.use_ads, use_diamonds=args.use_diamonds)
    except ValueError as error:
        raise SystemExit(str(error))
    farm.run()
    if farm.failed:
        raise SystemExit(farm.runner.stop_reason)


def run_gui(args: argparse.Namespace) -> None:
    install = 'python -m pip install -e ".[gui]"'
    try:
        from autoplay.gui.server import serve
    except ModuleNotFoundError as error:
        if error.name != "flask":
            raise
        raise SystemExit(f"The window needs Flask: {install}")
    if not args.browser and not args.no_browser:
        try:
            from autoplay.gui.window import open_window
        except ModuleNotFoundError as error:
            if error.name != "webview":
                raise
            print(f"Using the browser. For a window of its own: {install}")
        else:
            open_window()
            return
    serve(args.port, open_browser=not args.no_browser)


def show_board(screenshot: str | None) -> None:
    from autoplay.games.candy_crush.board import find_candies, find_move, format_board, to_grid
    screen = load_screen(screenshot)
    cells, _ = to_grid(find_candies(screen))
    print(format_board(cells))
    move = find_move(screen)
    print("Move: " + ("none" if move is None else f"{move[0]} -> {move[1]}"))


def load_screen(screenshot: str | None):
    """An image, or what the emulator shows now."""
    if screenshot:
        from autoplay.core.templates import read_image
        return read_image(screenshot)
    from autoplay.core.device import DeviceShell, choose_adb_device
    from autoplay.core.logger import Logger
    return DeviceShell(choose_adb_device().serial, Logger("autoplay")).screencap()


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
    tos.add_argument("--team", nargs="?", const="", metavar="SCREENSHOT",
                     help="show who is in the team during a battle: in an image, or in the emulator")
    tos.set_defaults(run=run_tos)

    cats = games.add_parser("cats", help="The Battle Cats")
    modes = cats.add_subparsers(dest="mode", required=True)
    battle = modes.add_parser("battle", help="play levels")
    battle.add_argument("--priority", type=parse_priority, default="1,3,8,5,6,7,9,2,0,4",
                        help="slots to deploy, most important first; 0-4 upper row, 5-9 lower row (%(default)s)")
    battle.add_argument("--use-catamin", action=argparse.BooleanOptionalAction, default=True,
                        help="use a Catamin A (喵力達A) when a level cannot be played again yet, or else pause "
                             "(default: use)")
    modes.add_parser("expedition", help="keep the Gamatoto expedition going")
    team = modes.add_parser("team", help="show the cats, their forms and prices")
    team.add_argument("screenshot", nargs="?", help="an image; leave out to look at the emulator")
    cats.set_defaults(run=run_cats)

    candy = games.add_parser("candy", help="Candy Crush Saga")
    modes = candy.add_subparsers(dest="mode", required=True)
    modes.add_parser("play", help="play level after level")
    board = modes.add_parser("board", help="show the board and the next move")
    board.add_argument("screenshot", nargs="?", help="an image; leave out to look at the emulator")
    candy.set_defaults(run=run_candy)

    thunder = games.add_parser("thunder", help="Thunder Fighter: Unite")
    thunder.add_argument("--stage", type=int, default=39, help="number on the map (%(default)s)")
    thunder.add_argument("--max-plays", type=int, default=25, help="0: until the stamina is used up (%(default)s)")
    thunder.add_argument("--use-ads", action="store_true", help="watch ads when the stamina is used up")
    thunder.add_argument("--use-diamonds", action="store_true", help="... or pay 50 diamonds, after the ads")
    thunder.set_defaults(run=run_thunder)

    gui = games.add_parser("gui", help="run Tower of Saviors or Thunder Fighter from a window")
    gui.add_argument("--browser", action="store_true", help="use the browser instead of a window")
    gui.add_argument("--no-browser", action="store_true", help="only serve the page, without opening anything")
    gui.add_argument("--port", type=int, default=8765, help="for the browser (%(default)s)")
    gui.set_defaults(run=run_gui)

    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
