# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import pytest

from trading_r1.contract.spec import MIN_DESCRIPTION_CHARS
from trading_r1.runtime.frontmatter import (
    FrontmatterError,
    as_str_list,
    check_named,
    named_fields,
    split_frontmatter,
)

_DESC = "d" * MIN_DESCRIPTION_CHARS


def test_split_returns_mapping_and_stripped_body() -> None:
    fm, body = split_frontmatter("---\nname: x\ntags: [a]\n---\n\nBody here.\n")

    assert fm == {"name": "x", "tags": ["a"]}
    assert body == "Body here."


def test_split_tolerates_leading_whitespace() -> None:
    fm, _ = split_frontmatter("\n\n---\na: 1\n---\nbody")

    assert fm == {"a": 1}


def test_split_empty_frontmatter_is_an_empty_mapping() -> None:
    fm, body = split_frontmatter("---\n---\nbody")

    assert (fm, body) == ({}, "body")


def test_dashes_inside_a_value_do_not_close_the_block() -> None:
    fm, body = split_frontmatter("---\ndescription: a --- b\n---\nbody")

    assert fm == {"description": "a --- b"}
    assert body == "body"


def test_missing_opening_fence_is_an_error_naming_the_source() -> None:
    with pytest.raises(FrontmatterError, match=r"\(SKILL\.md\) must start"):
        split_frontmatter("no fence", source="SKILL.md")


def test_unclosed_block_is_an_error() -> None:
    with pytest.raises(FrontmatterError, match="not closed"):
        split_frontmatter("---\nname: x\nbody")


def test_invalid_yaml_is_an_error() -> None:
    with pytest.raises(FrontmatterError, match="invalid YAML"):
        split_frontmatter("---\nname: [unclosed\n---\nbody")


def test_non_mapping_frontmatter_is_an_error() -> None:
    with pytest.raises(FrontmatterError, match="must be a mapping"):
        split_frontmatter("---\n- a\n- b\n---\nbody")


def test_as_str_list_handles_absent_string_and_list() -> None:
    assert as_str_list({}, "k") == ()
    assert as_str_list({"k": "a"}, "k") == ("a",)
    assert as_str_list({"k": ["a", 2]}, "k") == ("a", "2")


def test_as_str_list_rejects_other_types() -> None:
    with pytest.raises(FrontmatterError, match="string or list"):
        as_str_list({"k": {"a": 1}}, "k")


def test_named_fields_returns_name_and_description() -> None:
    fm = {"name": "n", "description": "d"}

    assert named_fields(fm, frozenset(fm), "skill") == ("n", "d")


def test_named_fields_rejects_unknown_keys() -> None:
    with pytest.raises(FrontmatterError, match="unknown keys"):
        named_fields({"name": "n", "description": "d", "x": 1}, frozenset({"name"}), "skill")


def test_named_fields_requires_string_name_and_description() -> None:
    with pytest.raises(FrontmatterError, match="needs string"):
        named_fields({"name": "n"}, frozenset({"name", "description"}), "skill")


def test_check_named_accepts_a_valid_spec() -> None:
    check_named("skill", "bond-analysis", _DESC, "body")


@pytest.mark.parametrize("name", ["Bond", "1abc", "a", "has_underscore", "has space"])
def test_check_named_rejects_non_kebab_names(name: str) -> None:
    with pytest.raises(FrontmatterError, match="kebab-case"):
        check_named("skill", name, _DESC, "body")


def test_check_named_rejects_short_description() -> None:
    with pytest.raises(FrontmatterError, match="description"):
        check_named("skill", "good-name", "short", "body")


def test_check_named_rejects_blank_body() -> None:
    with pytest.raises(FrontmatterError, match="body is empty"):
        check_named("skill", "good-name", _DESC, "  \n ")
