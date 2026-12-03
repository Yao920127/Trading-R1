# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import asyncio

import pytest
from pydantic import BaseModel

from trading_r1.contract.spec import (
    Output,
    Provenance,
    Result,
    ToolError,
    ToolSpec,
    catalog_summary,
)
from trading_r1.contract.units import Code, Fraction


class _Req(BaseModel):
    ticker: str


class _Out(Output):
    ticker: Code
    margin: Fraction


async def _handler(req: _Req) -> Result:
    return Result(_Out(ticker=req.ticker, margin=0.187), Provenance(source="test"))


def _spec(**overrides: object) -> ToolSpec:
    base = {
        "name": "demo_tool",
        "display_name": "data.equity.demo",
        "result_kind": "data",
        "tier": "deferred",
        "description": "A demo tool that does something worth routing on.",
        "request_schema": _Req,
        "handler": _handler,
        "output": _Out,
    }
    return ToolSpec(**{**base, **overrides})  # type: ignore[arg-type]


def test_name_with_dots_is_rejected() -> None:
    with pytest.raises(ValueError, match="violates"):
        _spec(name="data.equity.demo")


def test_short_description_is_rejected() -> None:
    with pytest.raises(ValueError, match="minimum"):
        _spec(description="too short")


def test_openai_schema_wraps_name_description_and_parameters() -> None:
    schema = _spec().openai_schema()

    assert schema["type"] == "function"
    assert schema["function"]["name"] == "demo_tool"
    assert "ticker" in schema["function"]["parameters"]["properties"]


def test_catalog_line_lists_required_arguments() -> None:
    line = _spec().catalog_line()

    assert line.startswith("- data.equity.demo (`demo_tool`, needs ticker): ")


def test_result_payload_is_json_and_text_is_rendered() -> None:
    result = asyncio.run(_spec().handler(_Req(ticker="AAPL")))

    assert result.payload == {"ticker": "AAPL", "margin": 0.187}
    assert result.text == "ticker=AAPL | margin=18.7%"


def test_output_rejects_unknown_fields() -> None:
    with pytest.raises(ValueError, match="Extra inputs"):
        _Out(ticker="x", margin=0.1, surprise=1)  # type: ignore[call-arg]


def test_tool_error_carries_code_and_retry() -> None:
    err = ToolError("down", code="unavailable", retry="later")

    assert (str(err), err.code, err.retry) == ("down", "unavailable", "later")


def test_catalog_summary_is_first_sentence_without_trailing_period() -> None:
    assert catalog_summary("Prices an option. Second sentence here.") == "Prices an option."


def test_catalog_summary_does_not_split_on_eg() -> None:
    text = "Compute things (e.g. this one) quickly. More."

    assert catalog_summary(text) == "Compute things (e.g. this one) quickly."


def test_catalog_summary_truncates_long_text_at_a_colon() -> None:
    text = "Lead-in to a list: " + "word " * 80

    assert catalog_summary(text) == "Lead-in to a list."


def test_catalog_summary_truncates_long_text_without_separator_at_a_word() -> None:
    summary = catalog_summary("word " * 80)

    assert summary.endswith(" ….")
    assert len(summary) <= 175
