# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import pytest

from trading_r1.contract.args import ArgsValidationError
from trading_r1.tools.compute.fixed_income.bond import bond_analytics, cashflows, price_at

from .helpers import spec_named


def test_cashflows_put_face_value_on_the_last_period() -> None:
    assert cashflows(2.0, 3, 100.0) == [2.0, 2.0, 102.0]


def test_price_at_discounts_each_flow() -> None:
    assert price_at([0.0, 110.0], 0.10) == pytest.approx(110 / 1.21)


def test_par_bond_prices_at_face_when_yield_equals_coupon() -> None:
    result = bond_analytics(0.05, 10, ytm=0.05)

    assert result["price"] == pytest.approx(100.0)
    assert result["premium_discount"] == "par"
    assert result["current_yield"] == pytest.approx(0.05)


def test_premium_and_discount_labels_follow_the_yield() -> None:
    assert bond_analytics(0.06, 10, ytm=0.04)["premium_discount"] == "premium"
    assert bond_analytics(0.03, 10, ytm=0.05)["premium_discount"] == "discount"


def test_zero_coupon_macaulay_duration_equals_maturity() -> None:
    result = bond_analytics(0.0, 10, frequency=1, ytm=0.05)

    assert result["price"] == pytest.approx(100 / 1.05**10)
    assert result["macaulay_duration"] == pytest.approx(10.0)
    assert result["modified_duration"] == pytest.approx(10 / 1.05)


def test_solving_ytm_from_price_round_trips() -> None:
    priced = bond_analytics(0.04, 7, ytm=0.065)

    solved = bond_analytics(0.04, 7, price=priced["price"])

    assert solved["ytm"] == pytest.approx(0.065, abs=1e-9)


def test_dv01_is_modified_duration_times_price_per_basis_point() -> None:
    result = bond_analytics(0.05, 5, ytm=0.05)

    assert result["dv01"] == pytest.approx(result["modified_duration"] * result["price"] * 1e-4)


def test_duration_convexity_estimate_tracks_the_true_repricing() -> None:
    base = bond_analytics(0.05, 10, ytm=0.05)
    up = bond_analytics(0.05, 10, ytm=0.06)

    actual = up["price"] / base["price"] - 1
    assert actual == pytest.approx(base["price_change_up_100bp_pct"], abs=5e-4)


def test_bond_shorter_than_one_period_still_pays_once() -> None:
    assert bond_analytics(0.04, 0.1, ytm=0.04)["n_periods"] == 1


@pytest.mark.parametrize(
    "args",
    [
        {"coupon_rate": 0.05, "years_to_maturity": 5},
        {"coupon_rate": 0.05, "years_to_maturity": 5, "ytm": 0.04, "price": 100},
        {"coupon_rate": 1.5, "years_to_maturity": 5, "ytm": 0.04},
        {"coupon_rate": 0.05, "years_to_maturity": 0, "ytm": 0.04},
    ],
    ids=["neither", "both", "coupon-too-high", "zero-maturity"],
)
def test_bond_rejects_bad_inputs(call_tool, args) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(spec_named("compute_fixed_income_bond"), args)


def test_bond_tool_returns_text_for_the_model(call_tool) -> None:
    result = call_tool(
        spec_named("compute_fixed_income_bond"),
        {"coupon_rate": 0.05, "years_to_maturity": 5, "ytm": 0.05},
    )

    assert "premium_discount=par" in result.text
