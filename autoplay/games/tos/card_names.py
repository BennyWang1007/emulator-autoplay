"""The names of all Tower of Saviors cards, taken from the game: which card has which id.

    python -m autoplay.games.tos.card_names

Writes card_names.json next to this file, from the bundles that sync_assets copied. Run that first to get new cards.
Several cards may share a name, such as a card and its later form.
"""
import json
import os
import re
import warnings
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from autoplay.config import config
from autoplay.games.tos.sync_assets import FALLBACK_UNITY_VERSION, write_atomic

CARD_NAMES = Path(__file__).with_name("card_names.json")
TEXT_NAME = "locale.monster.zh.production"
BATCH = 1000


def read_strings(data: bytes) -> dict[str, str]:
    """
    The texts of a locale file by key.

    It starts with a zero byte and the number of texts. Then follow key and text in turn, each after its length
    in bytes. Numbers are stored seven bits at a time, lowest first; the eighth bit says that more follow.
    """
    position = 1

    def number() -> int:
        nonlocal position
        value = shift = 0
        while True:
            byte = data[position]
            position += 1
            value |= (byte & 127) << shift
            shift += 7
            if byte < 128:
                return value

    def text() -> str:
        nonlocal position
        length = number()
        position += length
        if position > len(data):
            raise ValueError("The file ends in the middle of a text")
        return data[position - length:position].decode("utf-8")

    return {text(): text() for _ in range(number())}


def card_names(texts: dict[str, str]) -> dict[int, str]:
    names = {int(match[1]): name for key, name in texts.items() if name and (match := re.fullmatch(r"MONSTER_(\d+)", key))}
    return dict(sorted(names.items()))


def read_locale(path: Path) -> bytes | None:
    """The locale file, if this bundle holds it."""
    import UnityPy
    import UnityPy.config
    UnityPy.config.FALLBACK_UNITY_VERSION = FALLBACK_UNITY_VERSION  # type: ignore[assignment]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for obj in UnityPy.load(path.read_bytes()).objects:
                if obj.type.name == "TextAsset" and obj.peek_name() == TEXT_NAME:
                    return obj.read().m_Script.encode("utf-8", "surrogateescape")
    except Exception as error:      # One bad bundle must not stop the search
        print(f"  cannot read {path.name}: {error!r}")
    return None


def find_locales(bundle_dir: Path) -> Iterator[bytes]:
    """Look through the newest bundles first: an update leaves the older version of the file behind."""
    paths = sorted(bundle_dir.iterdir(), key=lambda path: path.stat().st_mtime, reverse=True)
    with ProcessPoolExecutor(max(1, min(8, (os.cpu_count() or 2) // 2))) as executor:
        for start in range(0, len(paths), BATCH):
            yield from filter(None, executor.map(read_locale, paths[start:start + BATCH], chunksize=20))


def main() -> None:
    data = next(find_locales(config.tos_bundle_dir), None)
    if data is None:
        raise SystemExit(f"No {TEXT_NAME} in {config.tos_bundle_dir}; run sync_assets first")
    names = card_names(read_strings(data))
    write_atomic(CARD_NAMES, (json.dumps(names, ensure_ascii=False, indent=0) + "\n").encode("utf-8"))
    print(f"{len(names)} names written to {CARD_NAMES}")


if __name__ == "__main__":
    main()
