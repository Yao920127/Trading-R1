# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import pytest

from trading_r1.contract.args import ArgsValidationError
from trading_r1.tools.compute.valuation.dcf import DCFRequest, compute_dcf
from trading_r1.tools.compute.valuation.wacc import CostOfCapitalRequest, compute_cost_of_capital

from .helpers import spec_named


def test_capm_only_cost_of_capital_equals_cost_of_equity() -> None:
    req = CostOfCapitalRequest(risk_free_rate=0.04, equity_risk_premium=0.05, beta=1.2)

    result = compute_cost_of_capital(req)

    assert result["cost_of_equity"] == pytest.approx(0.10)
    assert result["wacc"] == pytest.approx(0.10)
    assert result["method"] == "CAPM only"


def test_wacc_blends_equity_and_after_tax_debt_by_debt_to_equity() -> None:
    req = CostOfCapitalRequest(
        risk_free_rate=0.04,
        equity_risk_premium=0.05,
        beta=1.2,
        cost_of_debt=0.06,
        tax_rate=0.25,
        debt_to_equity=0.5,
    )

    result = compute_cost_of_capital(req)

    # E/V = 2/3 at 10% plus D/V = 1/3 at 6% * (1 - 25%)
    assert result["wacc"] == pytest.approx(2 / 3 * 0.10 + 1 / 3 * 0.045)
    assert result["components"]["equity_weight"] == pytest.approx(2 / 3)
    assert result["method"] == "CAPM + WACC"


def test_partial_debt_inputs_are_rejected(call_tool) -> None:
    with pytest.raises(ArgsValidationError, match="all be set"):
        call_tool(
            spec_named("compute_valuation_wacc"),
            {"risk_free_rate": 0.04, "equity_risk_premium": 0.05, "beta": 1, "cost_of_debt": 0.05},
        )


def test_gordon_growth_dcf_matches_hand_calculation() -> None:
    req = DCFRequest(
        fcf_schedule=[100.0, 100.0],
        discount_rate=0.10,
        terminal_growth_rate=0.0,
        net_debt=50.0,
        shares_outstanding=10.0,
    )

    result = compute_dcf(req)

    terminal_value = 100 / 0.10
    expected_ev = 100 / 1.1 + 100 / 1.1**2 + terminal_value / 1.1**2
    assert result["terminal_value"] == pytest.approx(terminal_value)
    assert result["enterprise_value"] == pytest.approx(expected_ev)
    assert result["equity_value"] == pytest.approx(expected_ev - 50)
    assert result["intrinsic_per_share"] == pytest.approx((expected_ev - 50) / 10)
    assert result["tv_share_of_ev"] == pytest.approx(terminal_value / 1.1**2 / expected_ev)


def test_exit_multiple_dcf_uses_ebitda_times_multiple() -> None:
    req = DCFRequest(
        fcf_schedule=[10.0],
        discount_rate=0.10,
        terminal_method="exit_multiple",
        terminal_ebitda=20.0,
        terminal_ebitda_multiple=8.0,
    )

    result = compute_dcf(req)

    assert result["terminal_value"] == 160.0
    assert result["intrinsic_per_share"] is None
    assert result["enterprise_value"] == pytest.approx((10 + 160) / 1.1)


def test_dcf_without_shares_omits_per_share_value() -> None:
    req = DCFRequest(fcf_schedule=[5.0], discount_rate=0.1, terminal_growth_rate=0.02)

    assert compute_dcf(req)["intrinsic_per_share"] is None


@pytest.mark.parametrize(
    "args",
    [
        {"fcf_schedule": [1], "discount_rate": 0.05, "terminal_growth_rate": 0.05},
        {"fcf_schedule": [1], "discount_rate": 0.05},
        {"fcf_schedule": [1], "discount_rate": 0.05, "terminal_method": "exit_multiple"},
        {"fcf_schedule": [], "discount_rate": 0.05, "terminal_growth_rate": 0.01},
    ],
    ids=["growth-not-below-rate", "growth-missing", "exit-inputs-missing", "empty-schedule"],
)
def test_invalid_dcf_requests_are_rejected(call_tool, args) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(spec_named("compute_valuation_dcf"), args)


def test_dcf_tool_returns_renderable_text_and_chainable_payload(call_tool) -> None:
    result = call_tool(
        spec_named("compute_valuation_dcf"),
        {"fcf_schedule": [100, 110], "discount_rate": 0.09, "terminal_growth_rate": 0.02},
    )

    assert result.payload["enterprise_value"] > 0
    assert "enterprise_value" in result.text
