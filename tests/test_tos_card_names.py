import json

import pytest

from autoplay.games.tos.analyzer import CardScreenAnalyzer
from autoplay.games.tos.card_names import CARD_NAMES, card_names, read_strings


def pack(text: str) -> bytes:
    data = text.encode()
    assert len(data) < 128 * 128
    length = [len(data)] if len(data) < 128 else [len(data) % 128 + 128, len(data) // 128]
    return bytes(length) + data


def test_reads_names_from_a_locale_file():
    texts = {"MONSTER_2": "高級水術士莫莉", "MONSTER_1": "莫莉" * 30, "MONSTER_REF_1": "", "MONSTER_-1200": "米拉珍", "MONSTER_3": ""}
    data = bytes([0, len(texts)]) + b"".join(pack(key) + pack(text) for key, text in texts.items()) + b"\0"
    assert read_strings(data) == texts
    assert list(card_names(texts).items()) == [(1, "莫莉" * 30), (2, "高級水術士莫莉")]


def test_a_cut_off_file_is_an_error():
    with pytest.raises(ValueError):
        read_strings(bytes([0, 1]) + pack("MONSTER_1") + b"\x09abc")


def test_the_saved_names_cover_every_card_in_use():
    names = json.loads(CARD_NAMES.read_text(encoding="utf-8"))
    assert {str(card_id) for card_id in CardScreenAnalyzer.NAME_TO_ID.values()} <= names.keys()
    assert names["10842"] == "破厄天弓 ‧ 帝鴻"
