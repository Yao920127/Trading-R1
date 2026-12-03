# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import math

import pytest

from trading_r1.contract.args import ArgsValidationError
from trading_r1.contract.spec import ToolError
from trading_r1.tools.compute.derivatives.black_scholes import black_scholes, bsm_price

from .helpers import spec_named

_ATM = {"spot": 100.0, "strike": 100.0, "years": 1.0, "rate": 0.05, "vol": 0.2}


def test_atm_call_and_put_match_textbook_values() -> None:
    call = black_scholes(**_ATM, option_type="call")
    put = black_scholes(**_ATM, option_type="put")

    assert call["price"] == pytest.approx(10.4506, abs=1e-4)
    assert put["price"] == pytest.approx(5.5735, abs=1e-4)
    assert call["delta"] == pytest.approx(0.6368, abs=1e-4)


def test_put_call_parity_holds_with_dividend_yield() -> None:
    q = 0.02
    call = bsm_price(**_ATM, option_type="call", dividend_yield=q)
    put = bsm_price(**_ATM, option_type="put", dividend_yield=q)

    parity = 100 * math.exp(-q) - 100 * math.exp(-0.05)
    assert call - put == pytest.approx(parity)


def test_call_and_put_share_gamma_and_vega_and_deltas_differ_by_discount() -> None:
    call = black_scholes(**_ATM, option_type="call")
    put = black_scholes(**_ATM, option_type="put")

    assert call["gamma"] == pytest.approx(put["gamma"])
    assert call["vega_per_point"] == pytest.approx(put["vega_per_point"])
    assert call["delta"] - put["delta"] == pytest.approx(1.0)


def test_intrinsic_and_time_value_split_the_price() -> None:
    result = black_scholes(spot=120, strike=100, years=0.5, rate=0.03, vol=0.25)

    assert result["intrinsic_value"] == 20
    assert result["time_value"] == pytest.approx(result["price"] - 20)
    assert result["time_value"] > 0


def test_greeks_use_the_documented_scaling() -> None:
    result = black_scholes(**_ATM)
    bumped = black_scholes(**{**_ATM, "vol": 0.21})

    assert bumped["price"] - result["price"] == pytest.approx(result["vega_per_point"], rel=0.02)


@pytest.mark.parametrize(
    "override",
    [{"spot": 0}, {"strike": -1}, {"years": 0}, {"years": 31}, {"vol": 0}, {"rate": 2}],
)
def test_black_scholes_rejects_out_of_range_inputs(call_tool, override) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(spec_named("compute_derivatives_black_scholes"), {**_ATM, **override})


def test_black_scholes_tool_reports_text_with_the_risk_neutral_caveat(call_tool) -> None:
    result = call_tool(spec_named("compute_derivatives_black_scholes"), _ATM)

    assert "risk-neutral pricing weight" in result.text
    assert result.payload["inputs"]["spot"] == 100


def test_implied_vol_recovers_the_volatility_that_priced_the_option(call_tool) -> None:
    quoted = bsm_price(**_ATM)

    result = call_tool(
        spec_named("compute_derivatives_implied_vol"),
        {
            "price": quoted,
            "spot": 100,
            "strike": 100,
            "years": 1,
            "rate": 0.05,
        },
    )

    assert result.payload["implied_volatility"] == pytest.approx(0.2, abs=1e-6)
    assert result.payload["greeks"]["delta"] == pytest.approx(0.6368, abs=1e-3)


def test_implied_vol_for_a_put_round_trips(call_tool) -> None:
    quoted = bsm_price(**{**_ATM, "vol": 0.35}, option_type="put")

    result = call_tool(
        spec_named("compute_derivatives_implied_vol"),
        {
            "price": quoted,
            "spot": 100,
            "strike": 100,
            "years": 1,
            "rate": 0.05,
            "option_type": "put",
        },
    )

    assert result.payload["implied_volatility"] == pytest.approx(0.35, abs=1e-6)


def test_implied_vol_below_the_no_arbitrage_floor_is_a_tool_error(call_tool) -> None:
    with pytest.raises(ToolError, match="no time value"):
        call_tool(
            spec_named("compute_derivatives_implied_vol"),
            {"price": 1.0, "spot": 150, "strike": 100, "years": 1, "rate": 0.05},
        )


def test_implied_vol_above_the_no_arbitrage_ceiling_is_a_tool_error(call_tool) -> None:
    with pytest.raises(ToolError, match="ceiling"):
        call_tool(
            spec_named("compute_derivatives_implied_vol"),
            {"price": 150.0, "spot": 100, "strike": 100, "years": 1, "rate": 0.05},
        )
