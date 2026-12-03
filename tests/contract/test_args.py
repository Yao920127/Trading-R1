# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import pytest
from pydantic import BaseModel, Field

from trading_r1.contract.args import Args, ArgsValidationError


class _Req(BaseModel):
    """A request docstring."""

    symbol: str = Field(..., description="Ticker.")
    days: int = Field(5, ge=1)


def test_validate_returns_model_instance_for_good_input() -> None:
    result = Args(_Req).validate({"symbol": "AAPL"})

    assert isinstance(result, _Req)
    assert result.days == 5


def test_validate_raises_one_error_type_with_path_aware_issues() -> None:
    with pytest.raises(ArgsValidationError) as caught:
        Args(_Req).validate({"days": 0})

    locs = {issue.loc for issue in caught.value.issues}
    assert locs == {"symbol", "days"}
    assert "symbol" in str(caught.value)


def test_validate_reports_error_kind() -> None:
    with pytest.raises(ArgsValidationError) as caught:
        Args(_Req).validate({"symbol": "A", "days": 0})

    assert caught.value.issues[0].kind == "greater_than_equal"


def test_json_schema_drops_generated_titles_and_description() -> None:
    schema = Args(_Req).json_schema()

    assert "title" not in schema
    assert "description" not in schema
    assert all("title" not in prop for prop in schema["properties"].values())


def test_json_schema_keeps_a_field_literally_named_title() -> None:
    class WithTitle(BaseModel):
        title: str

    schema = Args(WithTitle).json_schema()

    assert "title" in schema["properties"]


def test_json_schema_is_built_once() -> None:
    args = Args(_Req)

    assert args.json_schema() is args.json_schema()
