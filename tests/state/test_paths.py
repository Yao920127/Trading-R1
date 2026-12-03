# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import os
from pathlib import Path

import pytest

from trading_r1.state.paths import StateDirNotPrivateError, private_state_dir, state_dir


def test_state_dir_uses_tr1_home(tr1_home: Path) -> None:
    assert state_dir() == tr1_home.resolve()


def test_state_dir_defaults_to_dot_dir_in_home(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TR1_HOME")

    assert state_dir() == Path.home() / ".trading-r1"


def test_private_state_dir_creates_missing_directory_owner_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "fresh" / "state"
    monkeypatch.setenv("TR1_HOME", str(target))

    result = private_state_dir()

    assert result == target.resolve()
    assert result.stat().st_mode & 0o077 == 0


def test_private_state_dir_accepts_existing_private_directory(tr1_home: Path) -> None:
    assert private_state_dir() == tr1_home.resolve()


def test_private_state_dir_refuses_an_open_custom_directory(tr1_home: Path) -> None:
    os.chmod(tr1_home, 0o755)

    with pytest.raises(StateDirNotPrivateError, match="chmod 700"):
        private_state_dir()
