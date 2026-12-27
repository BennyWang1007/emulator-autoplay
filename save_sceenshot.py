
from datetime import datetime

from script_kit import ScriptTool

script_tool = ScriptTool()

now = datetime.now()
current_time = now.strftime("%Y-%m-%d_%H-%M-%S")
print("Current Time =", current_time)
path = "E:/screenshot_" + current_time + ".png"
script_tool.screencap(save=True, path=path)
