import threading
import time
import subprocess

from ppadb.device import Device as AdbDevice

from autoplay.core.script_tool import ScriptTool


class EventDefine:
    KEY_VOLUMEDOWN = "0072"
    KEY_VOLUMEUP = "0073"

    PRESS_DOWN = "00000001"
    PRESS_UP = "00000000"


class AdbEventHandler:
    _instance = None

    def __init__(self, device: AdbDevice):
        self.device = device
        self.volume_up_pressed = False
        self.volume_down_pressed = False
        self.power_button_pressed = False
        self.back_button_pressed = False

        self.event_shell = subprocess.Popen(
            ['adb', '-s', device.serial, 'shell', 'getevent'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE,
            text=True,
            shell=True
        )

        self.volume_up_callback = None
        self.volume_down_callback = None

        self._event_thread = threading.Thread(target=self._listen_for_events, daemon=True)
        self._event_thread.start()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _wait_for_stdout(self, callback):
        while True:
            line = self.event_shell.stdout.readline()
            if not line:
                break
            callback(line)

    def _listen_for_events(self):
        def callback(event):
            self._handle_event(event)

        # self.device.shell('getevent', handler=callback)
        self._wait_for_stdout(callback)

    def _handle_event(self, event: str):

        event_codes = event.strip().split()
        if len(event_codes) < 4:
            return
        # device_code = event_codes[0]
        key_code, value = event_codes[2], event_codes[3]

        match key_code:
            case EventDefine.KEY_VOLUMEDOWN:
                # print("Volume down pressed ( in handle event )")
                # already pressed
                if self.volume_down_pressed:
                    if value == EventDefine.PRESS_UP:
                        self.volume_down_pressed = False
                    return

                if value == EventDefine.PRESS_DOWN:
                    self.volume_down_pressed = True
                    if self.volume_down_callback is not None:
                        self.volume_down_callback()

            case EventDefine.KEY_VOLUMEUP:
                # print("Volume up pressed ( in handle event )")
                # already pressed
                if self.volume_up_pressed:
                    if value == EventDefine.PRESS_UP:
                        self.volume_up_pressed = False
                    return

                if value == EventDefine.PRESS_DOWN:
                    self.volume_up_pressed = True
                    if self.volume_up_callback is not None:
                        self.volume_up_callback()

            case "0074":
                self.power_button_pressed = (value == EventDefine.PRESS_DOWN)
            case "0076":
                self.back_button_pressed = (value == EventDefine.PRESS_DOWN)

    def set_volume_up_callback(self, callback):
        self.volume_up_callback = callback

    def set_volume_down_callback(self, callback):
        self.volume_down_callback = callback

    @property
    def volume_up(self):
        return self.volume_up_pressed

    @property
    def volume_down(self):
        return self.volume_down_pressed

    @property
    def power_button(self):
        return self.power_button_pressed

    @property
    def back_button(self):
        return self.back_button_pressed

    def reset(self):
        self.volume_up_pressed = False
        self.volume_down_pressed = False
        self.power_button_pressed = False
        self.back_button_pressed = False

    def __del__(self):
        self.device.shell('killall getevent')


if __name__ == "__main__":
    device = ScriptTool.get_adb_device()
    event_handler = AdbEventHandler(device)
    while True:
        if event_handler.volume_up:
            print("Volume up pressed")
            event_handler.reset()
        if event_handler.volume_down:
            print("Volume down pressed")
            event_handler.reset()
        if event_handler.power_button:
            print("Power button pressed")
            event_handler.reset()
        if event_handler.back_button:
            print("Back button pressed")
            event_handler.reset()
        time.sleep(0.1)
