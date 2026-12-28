from collections.abc import Callable
from typing import Literal


class TERM_COLORS:
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    ENDC = "\033[0m"


class Logger:

    __instances: dict = {}
    # The last lines on the screen and how often each was logged. Shared: all loggers write to the same screen.
    # Two, because a retry often logs two messages in turn
    __recent: list[list] = []
    RECENT_LINES = 2
    # Called with every message that is shown: the name of the logger, the level and the message
    listeners: list[Callable[[str, str, str], None]] = []

    def __new__(cls, *args, **kwargs):
        if args[0] not in cls.__instances:
            cls.__instances[args[0]] = super(Logger, cls).__new__(cls)
        return cls.__instances[args[0]]

    def __init__(self, name):
        self.name = name
        self.show_info = True
        self.show_debug = False
        self.show_error = True
        self.show_warning = True

    def get_logger(self, name: str | None = None):
        if name:
            return Logger(name)
        return self

    def set_level(self, level: Literal["info", "debug", "warning", "error"]) -> None:
        if level == "info":
            self.show_info = True
            self.show_debug = False
            self.show_error = True
            self.show_warning = True
        elif level == "debug":
            self.show_info = True
            self.show_debug = True
            self.show_error = True
            self.show_warning = True
        elif level == "warning":
            self.show_info = False
            self.show_debug = False
            self.show_error = True
            self.show_warning = True
        elif level == "error":
            self.show_info = False
            self.show_debug = False
            self.show_error = True
            self.show_warning = False

    def __log(self, method, message, color1: str = "", color2: str = ""):
        for listener in Logger.listeners:
            listener(self.name, method, str(message))
        log_str = f"{color1}[{self.name}] [{method}] {message}{color2}"
        recent = Logger.__recent
        for index, line in enumerate(recent):
            if line[0] == log_str:
                line[1] += 1
                # Up to that line, clear everything from there on, and write it again with the new count
                print(f"\033[{len(recent) - index}A\r\033[J", end="")
                for text, count in recent[index:]:
                    print(text if count == 1 else f"{text} (x{count})")
                return
        print(log_str)
        recent.append([log_str, 1])
        del recent[:-self.RECENT_LINES]

    def info(self, message):
        if not self.show_info:
            return
        self.__log("INFO", message)

    def debug(self, message):
        if not self.show_debug:
            return
        self.__log("DEBUG", message, TERM_COLORS.YELLOW, TERM_COLORS.ENDC)

    def error(self, message):
        if not self.show_error:
            return
        self.__log("ERROR", message, TERM_COLORS.RED, TERM_COLORS.ENDC)

    def warning(self, message):
        if not self.show_warning:
            return
        self.__log("WARNING", message, TERM_COLORS.YELLOW, TERM_COLORS.ENDC)
