# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

"""Shared fixtures: every test runs against a throwaway state directory and no network."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from trading_r1.contract.spec import Result, ToolSpec


@pytest.fixture(autouse=True)
def tr1_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point all persisted state at a private temp directory."""
    home = tmp_path / "tr1-home"
    home.mkdir(mode=0o700)
    monkeypatch.setenv("TR1_HOME", str(home))
    monkeypatch.setenv("TR1_SETTINGS_FILE", str(home / "settings.json"))
    return home


@pytest.fixture
def call_tool() -> Callable[[ToolSpec, dict[str, Any]], Result]:
    """Validate arguments through the tool's own contract, then run its handler."""

    def _call(spec: ToolSpec, args: dict[str, Any]) -> Result:
        request = spec.args.validate(args)
        return asyncio.run(spec.handler(request))

    return _call
