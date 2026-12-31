"""The page in a window of its own instead of a browser. It uses WebView2, which is part of Windows 11."""
import threading
import time

import webview
from werkzeug.serving import make_server

from autoplay.gui.server import create_app, create_tool
from autoplay.gui.session import Session

STOP_SECONDS = 10       # how long a running script gets to end before the window closes


def open_window() -> None:
    session = Session(create_tool)
    server = make_server("127.0.0.1", 0, create_app(session), threaded=True)     # any free port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    window = webview.create_window("autoplay", f"http://127.0.0.1:{server.server_port}",
                                   width=1180, height=980, min_size=(420, 600))
    assert window is not None

    def closing() -> bool:
        return not session.busy or window.create_confirmation_dialog("autoplay", "還在執行，要停止並關閉嗎？")

    window.events.closing += closing
    webview.start()     # returns once the window is closed
    session.stop()
    end = time.monotonic() + STOP_SECONDS
    while session.busy and time.monotonic() < end:
        time.sleep(0.1)
    server.shutdown()
