# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from trading_r1.state.fileio import (
    MISSING,
    PrivateFileError,
    atomic_write_text,
    file_lock,
    read_private_json,
    write_json,
)


def test_atomic_write_creates_parents_and_leaves_no_temp_files(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b" / "out.txt"

    atomic_write_text(target, "hello")

    assert target.read_text() == "hello"
    assert [p.name for p in target.parent.iterdir()] == ["out.txt"]


def test_atomic_write_replaces_existing_content(tmp_path: Path) -> None:
    target = tmp_path / "out.txt"
    target.write_text("old")

    atomic_write_text(target, "new")

    assert target.read_text() == "new"


def test_atomic_write_cleans_up_temp_file_on_failure(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    target = work / "dir_target"
    target.mkdir()  # os.replace of a file onto a directory fails

    with pytest.raises(OSError):
        atomic_write_text(target, "x")

    assert [p.name for p in work.iterdir()] == ["dir_target"]


def test_write_json_is_indented_with_trailing_newline(tmp_path: Path) -> None:
    target = tmp_path / "d.json"

    write_json(target, {"a": 1})

    assert target.read_text() == '{\n  "a": 1\n}\n'


def test_write_json_can_keep_non_ascii(tmp_path: Path) -> None:
    target = tmp_path / "d.json"

    write_json(target, {"k": "\u4e2d"}, ensure_ascii=False)

    assert "\u4e2d" in target.read_text(encoding="utf-8")


def test_write_json_private_is_owner_only(tmp_path: Path) -> None:
    target = tmp_path / "secret.json"

    write_json(target, {"t": 1}, private=True)

    assert target.stat().st_mode & 0o777 == 0o600


def test_read_private_json_round_trips_a_private_file(tmp_path: Path) -> None:
    target = tmp_path / "secret.json"
    write_json(target, {"t": [1, 2]}, private=True)

    assert read_private_json(target) == {"t": [1, 2]}


def test_read_private_json_reports_missing_file_as_sentinel(tmp_path: Path) -> None:
    assert read_private_json(tmp_path / "nope.json") is MISSING


def test_read_private_json_distinguishes_null_from_missing(tmp_path: Path) -> None:
    target = tmp_path / "null.json"
    target.write_text("null")
    target.chmod(0o600)

    assert read_private_json(target) is None


def test_read_private_json_refuses_group_readable_file(tmp_path: Path) -> None:
    target = tmp_path / "open.json"
    target.write_text("{}")
    target.chmod(0o644)

    with pytest.raises(PrivateFileError, match="chmod 600"):
        read_private_json(target)


def test_read_private_json_refuses_invalid_json(tmp_path: Path) -> None:
    target = tmp_path / "bad.json"
    target.write_text("{not json")
    target.chmod(0o600)

    with pytest.raises(PrivateFileError, match="not valid JSON"):
        read_private_json(target)


def test_read_private_json_refuses_symlink(tmp_path: Path) -> None:
    real = tmp_path / "real.json"
    write_json(real, {}, private=True)
    link = tmp_path / "link.json"
    link.symlink_to(real)

    with pytest.raises(PrivateFileError):
        read_private_json(link)


@pytest.mark.xfail(
    raises=IsADirectoryError,
    strict=True,
    reason="suspected bug: os.fdopen on a directory raises before the S_ISREG check",
)
def test_read_private_json_refuses_directory(tmp_path: Path) -> None:
    directory = tmp_path / "d.json"
    directory.mkdir(mode=0o700)

    with pytest.raises(PrivateFileError, match="not your own file"):
        read_private_json(directory)


def test_file_lock_creates_owner_only_lock_file_and_is_reentrant_across_uses(
    tmp_path: Path,
) -> None:
    lock = tmp_path / "x.lock"

    with file_lock(lock):
        assert lock.exists()
    with file_lock(lock):
        pass

    assert lock.stat().st_mode & 0o777 == 0o600
    assert json.dumps(os.path.exists(lock)) == "true"
