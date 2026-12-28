"""Bring the exported Tower of Saviors images up to date with the emulator.

    python -m autoplay.games.tos.sync_assets

Copies only the bundles this computer lacks, then exports images only from the
bundles not exported before. The game names each bundle after the SHA-1 of its
content, so a changed bundle always has a new name.
"""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import warnings
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from autoplay.config import config

DEVICE_BUNDLE_DIR = "/sdcard/Android/data/com.madhead.tos.zh.ex/files/bundlev2"
BUNDLE_NAME = re.compile(r"[0-9A-F]{40}")
# 1234i is one card, 1234 the same card over several positions of the team
CARD_ICONS = r"\d+i|\d{4,5}"
# Many bundles have their Unity version stripped; the others state their own
FALLBACK_UNITY_VERSION = "2022.3.36f1"
PULL_BATCH = 200  # Keeps the adb command line short enough
MANIFEST_NAME = ".exported_bundles.json"


def write_atomic(path: Path, data: bytes) -> None:
    """Write a file so that an interrupted run never leaves half of it."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def list_device_bundles(serial: str) -> set[str]:
    result = subprocess.run(
        ["adb", "-s", serial, "shell", f"ls {DEVICE_BUNDLE_DIR}"],
        capture_output=True, text=True, encoding="utf-8",
    )
    names = {name for name in result.stdout.split() if BUNDLE_NAME.fullmatch(name)}
    if result.returncode != 0 or not names:
        raise RuntimeError(f"No bundles found in {DEVICE_BUNDLE_DIR}: {result.stderr.strip()}")
    return names


def save_bundles(archive: bytes, bundle_dir: Path) -> set[str]:
    """Save the intact bundles of a tar archive and return their names."""
    saved = set()
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar:
            file = tar.extractfile(member)
            if file is None or not BUNDLE_NAME.fullmatch(member.name):
                continue
            data = file.read()
            # Differs while the game is still downloading the bundle
            if hashlib.sha1(data).hexdigest().upper() == member.name:
                write_atomic(bundle_dir / member.name, data)
                saved.add(member.name)
    return saved


def pull_bundles(serial: str, names: Iterable[str], bundle_dir: Path) -> set[str]:
    """Copy bundles from the device and return the names of those that arrived intact."""
    ordered = sorted(names)
    saved: set[str] = set()
    for start in range(0, len(ordered), PULL_BATCH):
        batch = ordered[start:start + PULL_BATCH]
        result = subprocess.run(
            ["adb", "-s", serial, "exec-out", f"cd {DEVICE_BUNDLE_DIR} && tar -cf - {' '.join(batch)}"],
            capture_output=True, check=True,
        )
        saved |= save_bundles(result.stdout, bundle_dir)
        print(f"  copied {len(saved)}/{len(ordered)}")
    return saved


def read_images(path: Path, pattern: str) -> tuple[str, dict[str, bytes], str | None]:
    """The bundle's name, its matching textures as PNG by name, and the error if it is unreadable."""
    import UnityPy
    import UnityPy.config
    from UnityPy.exceptions import UnityVersionFallbackWarning
    UnityPy.config.FALLBACK_UNITY_VERSION = FALLBACK_UNITY_VERSION  # type: ignore[assignment]
    images = {}
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UnityVersionFallbackWarning)
            for obj in UnityPy.load(path.read_bytes()).objects:
                if obj.type.name != "Texture2D" or not re.fullmatch(pattern, obj.peek_name() or ""):
                    continue
                texture = obj.read()
                buffer = io.BytesIO()
                texture.image.save(buffer, "PNG")
                images[texture.m_Name] = buffer.getvalue()
    except Exception as error:  # One bad bundle must not stop the other thousands
        return path.name, {}, repr(error)
    return path.name, images, None


def read_all(paths: list[Path], pattern: str) -> Iterator[tuple[str, dict[str, bytes], str | None]]:
    # Leave some of the computer to the emulator
    workers = max(1, min(8, (os.cpu_count() or 2) // 2))
    with ProcessPoolExecutor(workers) as executor:
        yield from executor.map(partial(read_images, pattern=pattern), paths, chunksize=50)


def load_manifest(path: Path) -> dict[str, list[str]]:
    """Bundles already exported, by the pattern they were exported with."""
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def export_images(names: Iterable[str], bundle_dir: Path, output_dir: Path, pattern: str) -> int:
    """Export the bundles not exported before, replacing older images. Returns the image count."""
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / MANIFEST_NAME
    manifest = load_manifest(manifest_path)
    done = set(manifest.get(pattern, []))
    paths = [bundle_dir / name for name in sorted(set(names) - done)]
    print(f"Exporting from {len(paths)} bundles")

    written: dict[str, str] = {}
    for bundle, images, error in read_all(paths, pattern):
        if error is not None:
            print(f"  cannot read {bundle}: {error}")
            continue
        for name, data in images.items():
            filename = re.sub(r'[<>:"/\\|?*]', "_", name) + ".png"
            if filename.lower() in written:
                print(f"  {filename} is in both {written[filename.lower()]} and {bundle}; kept the first")
                continue
            write_atomic(output_dir / filename, data)
            written[filename.lower()] = bundle
        done.add(bundle)

    manifest[pattern] = sorted(done)
    write_atomic(manifest_path, json.dumps(manifest).encode())
    return len(written)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Copy new game bundles and export their images.")
    parser.add_argument("--bundles", type=Path, default=config.tos_bundle_dir, help="where bundles are kept")
    parser.add_argument("--output", type=Path, default=config.tos_card_dir, help="where images are written")
    parser.add_argument("--pattern", default=CARD_ICONS,
                        help="regular expression for the whole texture name (default: card icons, %(default)s)")
    args = parser.parse_args(argv)

    from autoplay.core.device import choose_adb_device
    serial = choose_adb_device().serial
    args.bundles.mkdir(parents=True, exist_ok=True)
    on_device = list_device_bundles(serial)
    local = {path.name for path in args.bundles.iterdir()}
    missing = on_device - local
    print(f"{len(on_device)} bundles on the device, {len(missing)} new")
    saved = pull_bundles(serial, missing, args.bundles)
    if saved != missing:
        print(f"{len(missing - saved)} bundles were incomplete; run again once the game has finished downloading")

    # Bundles the game has dropped are left out: they may hold outdated versions of an image
    count = export_images(on_device & (local | saved), args.bundles, args.output, args.pattern)
    print(f"{count} images written to {args.output}")


if __name__ == "__main__":
    main()
