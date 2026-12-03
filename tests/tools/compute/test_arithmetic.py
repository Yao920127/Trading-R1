# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import math

import pytest

from trading_r1.contract.args import ArgsValidationError
from trading_r1.contract.spec import ToolError
from trading_r1.tools.compute.arithmetic import SPEC as CALC_SPEC
from trading_r1.tools.compute.arithmetic import safe_eval


def test_basic_precedence_and_power() -> None:
    assert safe_eval("2 + 3 * 4 ** 2") == 50


def test_percent_change_example_from_the_tool_description() -> None:
    assert safe_eval("(37-13)/13*100") == pytest.approx(184.6153846)


def test_named_values_and_series_functions() -> None:
    assert safe_eval("mean(xs) + k", {"xs": [1, 2, 3], "k": 10}) == 12
    assert safe_eval("len(xs)", {"xs": [4, 5]}) == 2


def test_values_may_be_expressions_over_earlier_values() -> None:
    assert safe_eval("b", {"a": 2, "b": "a * 5"}) == 10


def test_list_expression_evaluates_each_element() -> None:
    assert safe_eval("[1+1, 2*3]") == [2, 6]


def test_dict_expression_labels_each_result() -> None:
    assert safe_eval("{'sum': 1+2, 'prod': 2*3}") == {"sum": 3, "prod": 6}


def test_constants_and_math_functions() -> None:
    assert safe_eval("sqrt(16) + floor(2.9) + ln(e)") == pytest.approx(7.0)
    assert safe_eval("pi") == math.pi


def test_npv_and_irr_agree() -> None:
    flows = {"cf": [-100, 60, 60]}

    irr = safe_eval("irr(cf)", flows)

    assert safe_eval("npv(r, cf)", {**flows, "r": irr}) == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize(
    ("expression", "message"),
    [
        ("1/0", "division by zero"),
        ("1 +", "cannot parse"),
        ("__import__('os')", None),
        ("open('x')", None),
        ("unknown_name + 1", None),
        ("10 ** 10 ** 10", None),
        ("sqrt(-1)", "cannot evaluate"),
    ],
)
def test_unsafe_or_undefined_expressions_raise_tool_error(
    expression: str, message: str | None
) -> None:
    with pytest.raises(ToolError, match=message):
        safe_eval(expression)


def test_dict_keys_must_be_quoted_labels() -> None:
    with pytest.raises(ToolError, match="quoted labels"):
        safe_eval("{1: 2}")


def test_non_finite_results_are_refused() -> None:
    with pytest.raises(ToolError, match="not a finite number"):
        safe_eval("1e308 * 10")


def test_too_many_expressions_in_one_call_are_refused() -> None:
    with pytest.raises(ToolError, match="at most"):
        safe_eval("[" + ",".join(["1"] * 201) + "]")


def test_calc_tool_records_inputs_and_series_lengths(call_tool) -> None:
    result = call_tool(
        CALC_SPEC, {"expression": "sum(xs) * k", "values": {"xs": [1, 2, 3], "k": 2}}
    )

    assert result.payload["result"] == 12
    assert result.payload["inputs"] == {"k": 2}
    assert result.payload["series"] == {"xs": 3}


def test_calc_tool_rejects_boolean_values_and_reserved_names(call_tool) -> None:
    spec = CALC_SPEC

    with pytest.raises(ArgsValidationError, match="true/false"):
        call_tool(spec, {"expression": "x", "values": {"x": True}})
    with pytest.raises(ArgsValidationError, match="cannot be a value name"):
        call_tool(spec, {"expression": "1", "values": {"sum": 1}})
