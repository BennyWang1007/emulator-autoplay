
import os
import random
import subprocess
from typing import Literal

from ppadb.device import Device as AdbDevice

from autoplay.core.device import NO_WINDOW

ANDROID_DEVICE_TYPE = Literal["LdPlayer", "BlueStack", "Nox", "Else"]


class AdbEventController:
    # suitable for Asus Zenfone M2
    EV_SYN = 0
    EV_KEY = 1
    EV_ABS = 3

    SYN_REPORT = 0
    SYN_MT_REPORT = 2
    ABS_MT_POSITION_X = 53
    ABS_MT_POSITION_Y = 54
    ABS_MT_TRACKING_ID = 57
    BTN_TOUCH = 330

    ANDROID_DEVICE_TO_DEV = {
        "LdPlayer": '/dev/input/event2',
        "BlueStack": '/dev/input/event5',
        "Nox": '/dev/input/event4',
        "Else": '/dev/input/event1'
    }

    def __init__(self, device: AdbDevice, android_device: ANDROID_DEVICE_TYPE = "Else"):
        self.device = device
        self.set_android_device(android_device)
        self.adb_shell = subprocess.Popen(
            ['adb', 'shell'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            creationflags=NO_WINDOW,
        )
        self.get_device_resolution()

        self.time_between_events = 0.01
        self.time_between_moves = 0.05

        self.first_command = True
        self.long_command = ""

        print('AdbEventController initialized')

    def set_android_device(self, android_device: ANDROID_DEVICE_TYPE):
        self.android_device = android_device
        self.dev = self.ANDROID_DEVICE_TO_DEV.get(android_device, '/dev/input/event1')
        # if self.android_device == "LdPlayer":
        #     self.ABS_MT_TRACKING_ID = 58

    def get_device_resolution(self) -> None:
        output = self.device.shell('wm size')
        assert isinstance(output, str), "Failed to get device resolution"
        # Example output: "Physical size: 1080x1920"
        parts = output.strip().split(':')[-1].strip().split('x')
        self.screen_width = int(parts[1])
        self.screen_height = int(parts[0])
        print(f"Device resolution: {self.screen_width}x{self.screen_height}")

    def call(self, command):
        subprocess.run(f'adb -s {self.device.serial} shell "{command}"', shell=True, creationflags=NO_WINDOW)

    def add_command(self, command):
        if self.first_command:
            self.long_command = command
            self.first_command = False
        else:
            self.long_command += " && " + command

    def send_long_command(self):
        # print(f"Sending long command: {self.long_command}")
        self.call(self.long_command)
        self.long_command = ""
        self.first_command = True

    def _sendevent(self, type: int, code: int, value: int):
        self.add_command(f'sendevent {self.dev} {type} {code} {value}')

    def _send_SYN_REPORT(self):
        self._sendevent(self.EV_SYN, self.SYN_REPORT, 0)

    def _send_SYN_MT_REPORT(self):
        self._sendevent(self.EV_SYN, self.SYN_MT_REPORT, 0)

    def send_BTN_TOUCH_DOWN(self):
        self._sendevent(self.EV_KEY, self.BTN_TOUCH, 1)

    def send_BTN_TOUCH_UP(self):
        self._sendevent(self.EV_KEY, self.BTN_TOUCH, 0)

    def send_POSITION(self, x: int, y: int, last: bool = False):
        self._sendevent(self.EV_ABS, self.ABS_MT_POSITION_X, x)
        self._sendevent(self.EV_ABS, self.ABS_MT_POSITION_Y, y)
        if last and (self.android_device == "BlueStack" or self.android_device == "Nox"):
            self._send_SYN_MT_REPORT()
        self._send_SYN_REPORT()

    def _send_ABS_MT_TRACKING_ID(self, x: int):
        self._sendevent(self.EV_ABS, self.ABS_MT_TRACKING_ID, x)

    @staticmethod
    def rand_loc(max_offset: int):
        return random.randint(-max_offset // 5, max_offset // 5)

    def get_shell_response(self):
        output = []
        while True:
            line = self.adb_shell.stdout.readline()
            print(f"{line=}")
            if not line:
                break
            output.append(line)
            if line.strip() == '#':  # assuming shell prompt is '#'
                break

        return ''.join(output)

    def _send_ABS_MT_SLOT(self, slot: int):
        self._sendevent(self.EV_ABS, 0x2f, slot)

    def route_move(self, route, max_offset: int = 10):
        route_loc = [(x + self.rand_loc(max_offset), y + self.rand_loc(max_offset)) for x, y in route]

        # weird coordinate system of emulators
        if self.android_device == "LdPlayer":
            route_loc = [(y, self.screen_width - x) for x, y in route_loc]
            # pass
        elif self.android_device == "BlueStack":
            route_loc = [(self.screen_height - y, x) for x, y in route_loc]
            route_loc = [
                (int(float(x) / self.screen_height * 32768), int(float(y) / self.screen_width * 32768))
                for x, y in route_loc
            ]

        # print(f"Transformed Route in pixels: {route_loc}")
        if self.android_device == "LdPlayer":
            self._send_ABS_MT_SLOT(0)
            self._send_ABS_MT_TRACKING_ID(100)
            # self.send_POSITION(route_loc[0][0], route_loc[0][1])
            self.send_BTN_TOUCH_DOWN()
            # for x, y in route_loc[1:]:
            for x, y in route_loc:
                self._send_ABS_MT_SLOT(0)
                self.send_POSITION(x, y)
                # self.send_POSITION(y, x)
                # self.add_command(f"sleep {self.time_between_moves}")
                self._send_SYN_REPORT()
            self._send_ABS_MT_SLOT(0)
            self._send_ABS_MT_TRACKING_ID(-1)
            self.send_BTN_TOUCH_UP()

        # if self.android_device == "LdPlayer":
        #     self._send_ABS_MT_SLOT(0)
        #     self._send_ABS_MT_TRACKING_ID(100)
        # else:
        #     self._send_ABS_MT_TRACKING_ID(1)
        # self.send_BTN_TOUCH_DOWN()

        # for x, y in route_loc[:-1]:
        #     self._send_ABS_MT_SLOT(0)
        #     self.send_POSITION(x, y)
        #     # time.sleep(self.time_between_moves)
        #     # self.add_command(f"sleep 1")

        # self.send_POSITION(route_loc[-1][0], route_loc[-1][1], last=True)

        # if self.android_device == "LdPlayer":
        #     self._send_ABS_MT_SLOT(0)
        #     self.send_BTN_TOUCH_UP()
        # elif self.android_device == "BlueStack":
        #     self._send_SYN_MT_REPORT()
        # else:
        #     self._send_ABS_MT_TRACKING_ID(-1)
        #     self.send_BTN_TOUCH_UP()

        self._send_SYN_REPORT()
        # self.add_command("echo 'end of route_move'")
        self.add_command("echo ''")

        # print(f"{self.long_command=}")
        self.send_long_command()

        # assert self.adb_shell.stdout is not None
        # wait for the shell to finish
        # self.adb_shell.stdout.readline()

    def route_move_no_root(self, route, max_offset: int = 10):
        route_loc = [(x + self.rand_loc(max_offset), y + self.rand_loc(max_offset)) for x, y in route]
        self.add_command(f"input motionevent DOWN {route_loc[0][0]} {route_loc[0][1]}")
        for x, y in route_loc[1:]:
            self.add_command(f"input motionevent MOVE {x} {y}")
            self.add_command(f"sleep {self.time_between_moves}")
            # time.sleep(self.time_between_events)
        self.add_command(f"input motionevent UP {route_loc[-1][0]} {route_loc[-1][1]}")
        # print(f"{self.long_command=}")
        self.send_long_command()

    def close(self):
        if self.adb_shell:
            self.adb_shell.stdin.close()
            self.adb_shell.stdout.close()
            self.adb_shell.stderr.close()
            self.adb_shell.kill()
            self.adb_shell.wait()
            self.adb_shell = None

    def __del__(self):
        self.close()
        print('AdbEventController deleted')


command_example = """
adb shell "
sendevent /dev/input/event2 3 47 0;      # ABS_MT_SLOT = 0
sendevent /dev/input/event2 3 57 100;    # ABS_MT_TRACKING_ID = 100 (any positive)
sendevent /dev/input/event2 1 330 1;     # BTN_TOUCH down

sendevent /dev/input/event2 3 47 0;      # ABS_MT_SLOT = 0
sendevent /dev/input/event2 3 53 1146;    # ABS_MT_POSITION_X = 1146
sendevent /dev/input/event2 3 54 376;    # ABS_MT_POSITION_Y = 376
sendevent /dev/input/event2 0 0 0;       # SYN_REPORT

sendevent /dev/input/event2 3 47 0;      # same slot
sendevent /dev/input/event2 3 53 1295;
sendevent /dev/input/event2 3 54 524;
sendevent /dev/input/event2 0 0 0;

sendevent /dev/input/event2 3 47 0;
sendevent /dev/input/event2 3 57 -1;     # end of tracking
sendevent /dev/input/event2 1 330 0;     # BTN_TOUCH up
sendevent /dev/input/event2 0 0 0;
"
"""


if __name__ == "__main__":
    from autoplay.core.script_tool import ScriptTool

    x0, y0 = 0, 770
    rune_size = 150

    sample_route_grid = [(2, 2), (3, 3), (3, 4)]
    route = [((x + 0.5) * rune_size + x0, (y + 0.5) * rune_size + y0) for x, y in sample_route_grid]
    print(f"Route in pixels: {route}")

    device = ScriptTool.get_adb_device()
    controller = AdbEventController(device, android_device="LdPlayer")

    controller.route_move(route, max_offset=5)
    # print(command_example)
    # os.system(command_example)
