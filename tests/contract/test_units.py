# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import math

import pytest
from pydantic import BaseModel

from trading_r1.contract.units import Code, Fraction, Money, Number, Unit


class _Row(BaseModel):
    amount: Money
    ratio: Fraction
    label: Code


def test_non_finite_floats_become_none() -> None:
    row = _Row(amount=math.nan, ratio=math.inf, label="x")

    assert row.amount is None
    assert row.ratio is None


def test_finite_floats_pass_through_unchanged() -> None:
    row = _Row(amount=1234.5, ratio=0.187, label="AAPL")

    assert row.amount == 1234.5
    assert row.ratio == 0.187


def test_payload_with_non_finite_value_is_valid_json() -> None:
    row = _Row(amount=-math.inf, ratio=0.1, label="x")

    assert row.model_dump_json() == '{"amount":null,"ratio":0.1,"label":"x"}'


@pytest.mark.parametrize(
    ("annotation", "unit"),
    [(Money, "money"), (Fraction, "fraction"), (Number, "number"), (Code, "code")],
)
def test_json_schema_carries_the_unit(annotation: object, unit: str) -> None:
    class Model(BaseModel):
        field: annotation  # type: ignore[valid-type]

    prop = Model.model_json_schema()["properties"]["field"]

    assert prop["unit"] == unit


def test_unit_enum_values_are_lowercase_names() -> None:
    assert all(member.value == member.name.lower() for member in Unit)
