import cv2

from cv2.typing import MatLike

from autoplay.core.script_tool import ScriptTool


def tranform_screenshot(screenshot: MatLike) -> MatLike:
    if screenshot.shape[1] != 900:
        # make the width fixed to 900 and discard edges
        multiplier = 900 / screenshot.shape[1]
        new_height = int(screenshot.shape[0] * multiplier)
        screenshot = cv2.resize(screenshot, (900, new_height), interpolation=cv2.INTER_AREA)
        if new_height > 1600:
            start = (new_height - 1600) // 2
            screenshot = screenshot[start:start+1600]
    return screenshot


def main():
    script_tool = ScriptTool()
    script_tool.screencap()

    screen = tranform_screenshot(script_tool.screen)
    print(f"screenshot shape: {screen.shape}")

    cv2.namedWindow("screenshot", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("screenshot", 450, 800)
    cv2.imshow("screenshot", screen)
    cv2.waitKey(0)


if __name__ == "__main__":
    main()
