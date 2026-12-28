"""What the terminal shows after messages that repeat."""
import re

import pytest

from autoplay.core.logger import Logger


@pytest.fixture
def shown(capsys, monkeypatch):
    """Follow the escape codes the logger uses, and return the lines that stay on the screen."""
    monkeypatch.setattr(Logger, "_Logger__recent", [])

    def shown():
        lines = [""]
        for up, clear, text in re.findall(r"\033\[(\d+)A\r|(\033\[J)|([^\033]+|\033\[\d+m)", capsys.readouterr().out):
            if up:
                del lines[len(lines) - int(up):]        # clearing always follows, so drop them at once
                lines[-1] = ""
            elif text and not text.startswith("\033"):
                first, *rest = text.split("\n")
                lines[-1] += first
                lines += rest
        return lines[:-1]
    return shown


def test_counts_a_repeated_message(shown):
    for _ in range(3):
        Logger("runner").info("use skill")
    assert shown() == ["[runner] [INFO] use skill (x3)"]


def test_a_logger_does_not_overwrite_the_line_of_another(shown):
    """It used to leave "[runner] [INFO] use skill (x12)or 天空龍, trying again (x7)"."""
    runner, tos = Logger("runner"), Logger("tos")
    for _ in range(3):
        runner.info("use skill")
        tos.warning("No skill menu for 闇遊戲&歐西里斯的天空龍, trying again")
    runner.info("use skill")
    assert shown() == ["[runner] [INFO] use skill (x4)",
                       "[tos] [WARNING] No skill menu for 闇遊戲&歐西里斯的天空龍, trying again (x3)"]


def test_counts_again_after_other_messages(shown):
    for message in ("a", "b", "c", "a"):
        Logger("runner").info(message)
    assert shown() == [f"[runner] [INFO] {message}" for message in "abca"]
