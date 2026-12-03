# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

"""Helpers shared by the compute-tool tests."""

from __future__ import annotations

from trading_r1.contract.spec import ToolSpec
from trading_r1.tools.compute import COMPUTE_SPECS

_BY_NAME = {spec.name: spec for spec in COMPUTE_SPECS}


def spec_named(name: str) -> ToolSpec:
    return _BY_NAME[name]
