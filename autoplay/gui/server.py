"""The page to run the games from a browser: python -m autoplay gui

Only this computer can reach it. Pages of other sites cannot press its buttons: these need a header that a
browser does not let another site send, and the address must be the one of this computer.
"""
import threading
import webbrowser
from typing import Any

from flask import Flask, Response, abort, jsonify, request

from autoplay.config import config
from autoplay.core.device import list_adb_devices
from autoplay.core.templates import read_image
from autoplay.gui.games import GAMES, Game, with_changes
from autoplay.gui.session import Session, encode

HOSTS = ("127.0.0.1", "localhost")
MAX_LIMIT = 9999


def create_tool(serial: str) -> Any:
    from autoplay.core.script_tool import ScriptTool
    for device in list_adb_devices():
        if device.serial == serial:
            return ScriptTool(device, scale_factor=0.5)
    raise RuntimeError(f"找不到裝置 {serial}")


def describe(game: Game) -> dict:
    return {
        "key": game.key, "label": game.label, "choice_label": game.choice_label, "choices": game.choices(),
        "stages": game.stages, "stops": game.stops, "hint": game.hint,
        "options": game.options, "options_label": game.options_label,
        "rules": {name: {"stage": stage, "label": label} for name, (stage, label) in game.rules.items()},
        "levels": game.levels, "level_label": game.level_label, "min_plays": game.min_plays, "has_potions": game.has_potions,
    }


def limit(name: str, minimum: int) -> int | None:
    """A number of the request, or None when it was left out."""
    value = (request.get_json(silent=True) or {}).get(name)
    if value is None:
        return None
    if type(value) is not int or not minimum <= value <= MAX_LIMIT:
        abort(Response(f"{name} 要是 {minimum} 到 {MAX_LIMIT} 的整數", 400))
    return value


def changes(game: Game) -> dict[str, Any]:
    """The limits and options of the request."""
    options = (request.get_json(silent=True) or {}).get("options", {})
    if not isinstance(options, dict) or not options.keys() <= game.options.keys() \
            or any(type(value) is not bool for value in options.values()):
        abort(Response("選項不正確", 400))
    return {"max_plays": limit("max_plays", game.min_plays), "max_potions": limit("max_potions", 0), **options}


def level(game: Game) -> dict[str, int]:
    """The number that the user entered, for a game that has one."""
    value = (request.get_json(silent=True) or {}).get("level")
    if game.levels is None or value is None:
        return {}
    first, last = game.levels
    if type(value) is not int or not first <= value <= last:
        abort(Response(f"{game.level_label}要是 {first} 到 {last} 的整數", 400))
    return {"level": value}


def create_app(session: Session) -> Flask:
    app = Flask(__name__)
    app.json.sort_keys = False     # type: ignore[attr-defined]     # the stages are in the order of a play

    @app.before_request
    def only_this_page() -> None:
        if request.host.rsplit(":", 1)[0] not in HOSTS:
            abort(403)
        if request.method != "GET" and request.headers.get("X-Autoplay") != "1":
            abort(403)

    @app.errorhandler(RuntimeError)
    def show_error(error: RuntimeError) -> tuple[str, int]:
        return str(error), 409

    def find_settings(key: Any, choice: Any) -> tuple[Game, Any]:
        game = GAMES.get(key) if isinstance(key, str) else None
        if game is None or choice not in game.choices():
            abort(404)
        return game, game.load(choice)

    def serial() -> str:
        value = (request.get_json(silent=True) or {}).get("device")
        return value if isinstance(value, str) and value else abort(Response("沒有選擇裝置", 400))

    @app.get("/")
    def page() -> Response:
        return app.send_static_file("index.html")

    @app.get("/api/setup")
    def setup() -> Response:
        try:
            devices = [device.serial for device in list_adb_devices()]
        except Exception:       # adb is missing or does not answer; the page can still show the games
            devices = []
        return jsonify(devices=devices, games=[describe(game) for game in GAMES.values()])

    @app.get("/api/games/<key>/<choice>")
    def settings(key: str, choice: str) -> Response:
        game, found = find_settings(key, choice)
        return jsonify(game.describe(found))

    @app.get("/api/cards/<int:card_id>.png")
    def card(card_id: int) -> Response:
        path = config.tos_card_dir / f"{card_id:04d}i.png"
        if not path.is_file():
            abort(404)
        # The picture is only the top left part of the texture
        return Response(encode(read_image(path)[:160, :160], ".png"), mimetype="image/png", headers={"Cache-Control": "max-age=86400"})

    @app.get("/api/state")
    def state() -> Response:
        return jsonify(session.state(request.args.get("log", 0, int)))

    @app.get("/api/frame.jpg")
    def frame() -> Response:
        data = session.frame_jpeg()
        return Response(data, mimetype="image/jpeg", headers={"Cache-Control": "no-store"}) if data else abort(404)

    @app.post("/api/start")
    def start() -> Response:
        body = request.get_json(silent=True) or {}
        game, chosen = find_settings(body.get("game"), body.get("profile"))
        session.start(serial(), game, with_changes(chosen, {**changes(game), **level(game)}))
        return jsonify(ok=True)

    @app.post("/api/limits")
    def limits() -> Response:
        if session.game:
            session.change(changes(session.game))
        return jsonify(ok=True)

    @app.post("/api/<any(pause,resume,stop):button>")
    def press(button: str) -> Response:
        getattr(session, button)()
        return jsonify(ok=True)

    @app.post("/api/capture")
    def capture() -> Response:
        session.capture(serial())
        return jsonify(ok=True)

    @app.post("/api/screenshot")
    def screenshot() -> Response:
        label = (request.get_json(silent=True) or {}).get("label", "")
        return jsonify(path=str(session.save_screenshot(str(label)[:40])))

    return app


def serve(port: int, open_browser: bool = True) -> None:
    url = f"http://127.0.0.1:{port}"
    print(f"{url}  (Ctrl+C to end)")
    if open_browser:
        threading.Timer(1, webbrowser.open, [url]).start()
    create_app(Session(create_tool)).run("127.0.0.1", port, threaded=True)
