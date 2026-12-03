# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from trading_r1.contract.args import ArgsValidationError
from trading_r1.tools.compute import COMPUTE_SPECS


def test_compute_tool_names_are_unique() -> None:
    names = [spec.name for spec in COMPUTE_SPECS]

    assert len(names) == len(set(names))


@pytest.mark.parametrize("spec", COMPUTE_SPECS, ids=lambda s: s.name)
def test_spec_follows_the_compute_naming_grammar(spec: Any) -> None:
    parts = spec.display_name.split(".")

    assert parts[0] == "compute"
    assert len(parts) == 3
    assert spec.name == spec.display_name.replace(".", "_")


@pytest.mark.parametrize("spec", COMPUTE_SPECS, ids=lambda s: s.name)
def test_spec_is_deferred_compute_kind_and_documented(spec: Any) -> None:
    assert spec.tier == "deferred"
    assert spec.result_kind == "compute"
    assert spec.catalog_line().startswith(f"- {spec.display_name} (`{spec.name}`")


@pytest.mark.parametrize("spec", COMPUTE_SPECS, ids=lambda s: s.name)
def test_spec_emits_a_json_schema_for_its_arguments(spec: Any) -> None:
    schema = spec.openai_schema()["function"]["parameters"]

    assert schema["type"] == "object"


@pytest.mark.parametrize("spec", COMPUTE_SPECS, ids=lambda s: s.name)
def test_spec_rejects_an_empty_argument_object_when_inputs_are_required(spec: Any) -> None:
    required = spec.args.json_schema().get("required")
    if not required:
        pytest.skip("every argument is optional")

    with pytest.raises(ArgsValidationError):
        spec.args.validate({})


def test_handlers_are_coroutine_functions() -> None:
    assert all(asyncio.iscoroutinefunction(spec.handler) for spec in COMPUTE_SPECS)
