"""Copying bundles and exporting images, without an emulator or real bundles."""
import hashlib
import io
import tarfile

import pytest

from autoplay.games.tos import sync_assets


def bundle_name(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest().upper()


def make_tar(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def test_only_intact_bundles_are_saved(tmp_path):
    good, partial = bundle_name(b"good"), bundle_name(b"complete")
    archive = make_tar({good: b"good", partial: b"compl", "../escape": b"x"})
    assert sync_assets.save_bundles(archive, tmp_path) == {good}
    assert [path.name for path in tmp_path.iterdir()] == [good]


@pytest.fixture
def read_log(monkeypatch):
    """Replaces the decoder; returns the bundles it was asked for on each export."""
    log = []

    def read_all(paths, pattern):
        log.append([path.name for path in paths])
        for path in paths:
            if path.name == "BAD":
                yield path.name, {}, "broken"
            else:
                yield path.name, {"0001i": path.name.encode()}, None

    monkeypatch.setattr(sync_assets, "read_all", read_all)
    return log


def test_exported_bundles_are_skipped_and_failures_retried(tmp_path, read_log):
    def export(names, pattern=sync_assets.CARD_ICONS):
        return sync_assets.export_images(names, tmp_path, tmp_path / "out", pattern)

    assert export({"A", "BAD"}) == 1
    assert export({"A", "B", "BAD"}) == 1
    assert (tmp_path / "out/0001i.png").read_bytes() == b"B"  # Newer image replaces the old
    export({"A"}, pattern=".*")  # Another pattern has its own record
    assert read_log == [["A", "BAD"], ["B", "BAD"], ["A"]]


def test_same_image_name_in_one_run_keeps_the_first(tmp_path, read_log, capsys):
    assert sync_assets.export_images({"A", "B"}, tmp_path, tmp_path / "out", ".*") == 1
    assert (tmp_path / "out/0001i.png").read_bytes() == b"A"
    assert "kept the first" in capsys.readouterr().out
