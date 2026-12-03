# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from trading_r1.contract.args import Args
from trading_r1.runtime.arg_coercion import coerce_args


class _Nested(BaseModel):
    a: int


class _Req(BaseModel):
    closes: list[float]
    names: list[str] | None = None
    nested: _Nested | None = None
    matrix: list[list[float]] | None = None
    side: Literal["call", "put"] = "call"
    label: str = ""


_SCHEMA = Args(_Req)


def test_json_string_for_list_field_is_parsed() -> None:
    assert coerce_args({"closes": "[1, 2, 3]"}, _SCHEMA) == {"closes": [1, 2, 3]}


def test_json_string_for_optional_list_field_is_parsed() -> None:
    assert coerce_args({"names": '["a", "b"]'}, _SCHEMA) == {"names": ["a", "b"]}


def test_json_string_for_nested_object_field_is_parsed() -> None:
    assert coerce_args({"nested": '{"a": 1}'}, _SCHEMA) == {"nested": {"a": 1}}


def test_surrounding_whitespace_does_not_block_parsing() -> None:
    assert coerce_args({"closes": "  [1]  "}, _SCHEMA) == {"closes": [1]}


def test_unparseable_string_is_left_for_validation() -> None:
    args = {"closes": "[1, 2,"}

    assert coerce_args(args, _SCHEMA) == args


def test_string_for_scalar_field_is_never_parsed() -> None:
    args = {"label": "[not a list]", "side": "call"}

    assert coerce_args(args, _SCHEMA) == args


def test_plain_string_for_list_field_is_left_alone() -> None:
    assert coerce_args({"closes": "prev:e1.closes"}, _SCHEMA) == {"closes": "prev:e1.closes"}


def test_wrapped_reference_for_list_of_scalars_is_unwrapped() -> None:
    assert coerce_args({"closes": ["prev:e1.closes"]}, _SCHEMA) == {"closes": "prev:e1.closes"}


def test_wrapped_reference_for_optional_list_of_scalars_is_unwrapped() -> None:
    assert coerce_args({"names": ["prev:e1.names"]}, _SCHEMA) == {"names": "prev:e1.names"}


def test_wrapped_reference_for_list_of_lists_stays_wrapped() -> None:
    args = {"matrix": ["prev:e1.rows"]}

    assert coerce_args(args, _SCHEMA) == args


def test_one_element_list_of_a_non_reference_stays_wrapped() -> None:
    args = {"closes": [1.5]}

    assert coerce_args(args, _SCHEMA) == args


def test_input_is_not_mutated() -> None:
    args = {"closes": "[1]"}

    coerce_args(args, _SCHEMA)

    assert args == {"closes": "[1]"}


def test_non_mapping_args_are_returned_as_is() -> None:
    assert coerce_args("oops", _SCHEMA) == "oops"
    assert coerce_args(None, _SCHEMA) is None


def test_unknown_keys_pass_through() -> None:
    assert coerce_args({"zzz": "[1]"}, _SCHEMA) == {"zzz": "[1]"}


def test_ref_to_enum_def_is_not_treated_as_container() -> None:
    class Req(BaseModel):
        side: Literal["a", "b"]

    assert coerce_args({"side": "[a]"}, Args(Req)) == {"side": "[a]"}
