# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
from pathlib import Path

import pytest

from trading_r1.state.settings import SettingsStore, default_settings_file, persisted_backbone


def test_missing_file_reads_as_empty_without_a_problem(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "s.json")

    assert store.read() == ({}, None)


def test_update_persists_and_returns_merged_settings(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "s.json")

    store.update({"backbone": "gpt", "sync": True})
    result = store.update({"sync": False})

    assert result == {"backbone": "gpt", "sync": False}
    assert json.loads((tmp_path / "s.json").read_text()) == result


def test_update_with_none_forgets_the_key(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "s.json")
    store.update({"backbone": "gpt"})

    store.update({"backbone": None})

    assert store.get() == {}


def test_get_backbone_ignores_non_string_and_empty_values(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    store = SettingsStore(path)

    path.write_text(json.dumps({"backbone": 5}))
    assert store.get_backbone() is None
    path.write_text(json.dumps({"backbone": ""}))
    assert store.get_backbone() is None
    path.write_text(json.dumps({"backbone": "claude"}))
    assert store.get_backbone() == "claude"


def test_unparseable_file_reads_as_empty_and_says_why(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    path.write_text("{oops")

    data, problem = SettingsStore(path).read()

    assert data == {}
    assert problem is not None
    assert "JSONDecodeError" in problem


def test_non_mapping_file_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    path.write_text("[1]")

    assert SettingsStore(path).read() == ({}, f"{path} does not hold settings")


def test_writing_over_unreadable_file_keeps_a_copy_and_turns_sync_off(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    path.write_text("{oops")

    result = SettingsStore(path).update({"backbone": "x"})

    assert result == {"sync": False, "backbone": "x"}
    assert (tmp_path / "s.json.unreadable").read_text() == "{oops"


def test_default_settings_file_honors_env(tr1_home: Path) -> None:
    assert default_settings_file() == tr1_home / "settings.json"


def test_default_settings_file_falls_back_to_state_dir(
    tr1_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TR1_SETTINGS_FILE")

    assert default_settings_file() == tr1_home.resolve() / "settings.json"


def test_persisted_backbone_reads_the_default_store() -> None:
    SettingsStore().update({"backbone": "sticky"})

    assert persisted_backbone() == "sticky"
