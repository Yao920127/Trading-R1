# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import BaseModel

import trading_r1
from trading_r1.contract.spec import Output, Result, ToolSpec
from trading_r1.runtime.skill_registry import SkillRegistry, SkillSpec, load_skill_registry
from trading_r1.runtime.taxonomy import (
    DISCIPLINE_SPECS,
    DOMAIN_SPECS,
    DOMAINS,
    FAMILIES,
    FOUNDATION_FAMILIES,
    PACK_FAMILIES,
    classify_issues,
    classify_skill,
    classify_tool,
)
from trading_r1.runtime.tool_registry import ToolRegistry
from trading_r1.tools.compute import COMPUTE_SPECS


class _Req(BaseModel):
    x: int = 0


class _Out(Output):
    pass


async def _handler(req: _Req) -> Result:
    return Result(_Out())


def _tool(display_name: str, tier: str = "deferred") -> ToolSpec:
    return ToolSpec(
        name=display_name.replace(".", "_"),
        display_name=display_name,
        result_kind="data",
        tier=tier,  # type: ignore[arg-type]
        description="A tool description that is long enough to route on.",
        request_schema=_Req,
        handler=_handler,
        output=_Out,
    )


def _skill(name: str, domain: str) -> SkillSpec:
    return SkillSpec(name=name, description="d" * 40, body="steps", domain=domain)


def _registry(*specs: ToolSpec) -> ToolRegistry:
    reg = ToolRegistry()
    for spec in specs:
        reg.register(spec)
    return reg


def test_foundation_and_pack_families_partition_the_families() -> None:
    assert FOUNDATION_FAMILIES | PACK_FAMILIES == FAMILIES
    assert not FOUNDATION_FAMILIES & PACK_FAMILIES


def test_every_domain_rolls_up_to_a_known_discipline() -> None:
    assert {spec.discipline for spec in DOMAIN_SPECS.values()} <= set(DISCIPLINE_SPECS)


def test_domain_orders_are_unique() -> None:
    orders = [spec.order for spec in DOMAIN_SPECS.values()]

    assert len(orders) == len(set(orders))


def test_classify_tool_for_a_domain_pack_tool() -> None:
    assert classify_tool(_tool("compute.valuation.dcf")) == ("compute", "valuation")


def test_classify_tool_for_a_foundation_tool_has_no_domain() -> None:
    assert classify_tool(_tool("core.calc", "core")) == ("core", None)
    assert classify_tool(_tool("web.search", "core")) == ("web", None)


def test_classify_skill_uses_declared_domain_or_none() -> None:
    assert classify_skill(_skill("bond-notes", "fixed_income")) == ("workflow", "fixed_income")
    assert classify_skill(_skill("misc-notes", "")) == ("workflow", None)


def test_classify_issues_is_empty_for_a_valid_registry() -> None:
    reg = _registry(_tool("core.calc", "core"), _tool("data.equity.profile"))

    assert classify_issues(reg) == []


def test_classify_issues_flags_unknown_family() -> None:
    issues = classify_issues(_registry(_tool("bogus.thing", "core")))

    assert issues == ["tool 'bogus.thing': unknown family 'bogus'"]


def test_classify_issues_flags_pack_tool_without_domain() -> None:
    issues = classify_issues(_registry(_tool("compute.calc")))

    assert issues == ["tool 'compute.calc': compute tool without a domain segment"]


def test_classify_issues_flags_unknown_domain() -> None:
    issues = classify_issues(_registry(_tool("data.astrology.horoscope")))

    assert issues == ["tool 'data.astrology.horoscope': unknown domain 'astrology'"]


def test_classify_issues_flags_skill_domain_problems() -> None:
    skills = SkillRegistry()
    skills.register(_skill("no-domain", ""))
    skills.register(_skill("bad-domain", "astrology"))
    skills.register(_skill("good-domain", "risk"))

    issues = classify_issues(ToolRegistry(), skills)

    assert issues == [
        "skill 'bad-domain': unknown domain 'astrology'",
        "skill 'no-domain': no `domain` declared",
    ]


def test_every_compute_tool_resolves_in_the_taxonomy() -> None:
    reg = _registry(*COMPUTE_SPECS)

    assert classify_issues(reg) == []


def test_every_bundled_skill_resolves_in_the_taxonomy() -> None:
    skills_root = Path(trading_r1.__file__).parent / "skills"

    skills = load_skill_registry(skills_root)

    assert skills.names()
    assert classify_issues(ToolRegistry(), skills) == []


@pytest.mark.parametrize("domain", sorted(DOMAINS))
def test_domain_titles_are_non_empty(domain: str) -> None:
    assert DOMAIN_SPECS[domain].title
