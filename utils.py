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

    def __new__(cls, *args, **kwargs):
        if args[0] not in cls.__instances:
            cls.__instances[args[0]] = super(Logger, cls).__new__(cls)
        return cls.__instances[args[0]]

    def __init__(self, name):
        self.name = name
        self.__prev_log = None
        self.same_logs_count = 1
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
        log_str = f"{color1}[{self.name}] [{method}] {message}{color2}"
        # print(self.__prev_log, self.__prev_log == log_str)
        if log_str == self.__prev_log:
            self.same_logs_count += 1
            # back to beginning of previous line
            print("\033[A                             \033[A")
            print(log_str + f" (x{self.same_logs_count})")
        else:
            print(log_str)
            self.__prev_log = log_str
            self.same_logs_count = 1
        # print(f"{color1}[{self.name}] [{method}] {message}{color2}")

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
