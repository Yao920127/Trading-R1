# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from trading_r1.providers import ModelProfile
from trading_r1.runtime.context_budget import (
    compact_at,
    estimate_tokens,
    over_budget,
    schema_tokens,
    trigger_tokens,
    window_of,
)
from trading_r1.state.runtime_config import RecoveryConfig


def _profile(window: int | None = None) -> ModelProfile:
    return ModelProfile(name="p", model="m", context_window=window)


def test_estimate_of_nothing_is_zero() -> None:
    assert estimate_tokens(None) == 0
    assert estimate_tokens([]) == 0


def test_estimate_rounds_chars_up_and_adds_per_message_overhead() -> None:
    messages = [{"role": "user", "content": "x" * 9}]

    assert estimate_tokens(messages) == 3 + 4  # ceil(9/4) + overhead


def test_estimate_counts_tool_calls_name_and_call_id() -> None:
    plain = estimate_tokens([{"content": "hi"}])
    rich = estimate_tokens(
        [{"content": "hi", "tool_calls": [{"id": "1"}], "name": "tool", "tool_call_id": "abc"}]
    )

    assert rich > plain


def test_estimate_counts_structured_content() -> None:
    assert estimate_tokens([{"content": [{"type": "text", "text": "x" * 100}]}]) > 25


def test_estimate_counts_only_reasoning_items_of_native_payload() -> None:
    base = {"content": "a"}
    with_reasoning = {
        **base,
        "_native": {"items": [{"type": "thinking", "thinking": "y" * 400}]},
    }
    with_other = {**base, "_native": {"items": [{"type": "text", "text": "y" * 400}]}}

    assert estimate_tokens([with_reasoning]) > 100
    assert estimate_tokens([with_other]) == estimate_tokens([base])


def test_estimate_skips_non_dict_messages_but_counts_their_overhead() -> None:
    assert estimate_tokens(["junk"]) == 4  # type: ignore[list-item]


def test_schema_tokens_of_nothing_is_zero() -> None:
    assert schema_tokens(None) == 0
    assert schema_tokens([]) == 0


def test_schema_tokens_grows_with_schema_size() -> None:
    assert schema_tokens([{"a": "x" * 400}]) > schema_tokens([{"a": "x"}])


def test_window_of_prefers_profile_over_default() -> None:
    recovery = RecoveryConfig(context_window=1000)

    assert window_of(_profile(5000), recovery) == 5000
    assert window_of(_profile(None), recovery) == 1000


def test_compact_at_is_fraction_of_window() -> None:
    recovery = RecoveryConfig(context_window=1000, compaction_threshold=0.5)

    assert compact_at(_profile(None), recovery) == 500


def test_compact_at_is_none_when_auto_compact_is_off() -> None:
    assert compact_at(_profile(), RecoveryConfig(auto_compact=False)) is None


def test_trigger_tokens_leaves_room_for_output() -> None:
    assert trigger_tokens(window=1000, max_tokens=300) == 700
    assert trigger_tokens(window=1000, max_tokens=100, fraction=0.5) == 500


def test_trigger_tokens_never_negative() -> None:
    assert trigger_tokens(window=100, max_tokens=500) == 0


def test_over_budget_flips_when_messages_exceed_trigger() -> None:
    small = [{"content": "x" * 40}]
    big = [{"content": "x" * 4000}]

    assert not over_budget(small, window=1000, max_tokens=100)
    assert over_budget(big, window=1000, max_tokens=100)


def test_over_budget_counts_tool_schemas() -> None:
    messages = [{"content": "x" * 400}]
    tools = [{"d": "y" * 3400}]

    assert not over_budget(messages, window=1000, max_tokens=100)
    assert over_budget(messages, window=1000, max_tokens=100, tools=tools)
