# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import pytest

from trading_r1.contract.args import ArgsValidationError

from .helpers import spec_named

_RETURNS = [0.01, -0.005, 0.02, 0.0, -0.01, 0.015, 0.005, -0.002, 0.012, 0.003]


def _performance(call_tool, **extra):
    return call_tool(
        spec_named("compute_portfolio_performance"),
        {"returns": _RETURNS, "periods_per_year": 252, **extra},
    ).payload


def test_performance_reports_cumulative_return_and_observation_count(call_tool) -> None:
    payload = _performance(call_tool)

    expected = 1.0
    for r in _RETURNS:
        expected *= 1 + r
    assert payload["cumulative_return"] == pytest.approx(expected - 1)
    assert payload["n_obs"] == len(_RETURNS)
    assert payload["years"] == pytest.approx(len(_RETURNS) / 252)


def test_performance_withholds_annualized_return_under_a_year(call_tool) -> None:
    assert _performance(call_tool)["annualized_return"] is None


def test_performance_annualizes_after_a_full_year(call_tool) -> None:
    result = call_tool(
        spec_named("compute_portfolio_performance"),
        {"returns": [0.01, -0.005, 0.02, 0.0] * 3, "periods_per_year": 12},
    )

    assert result.payload["annualized_return"] is not None


def test_performance_max_drawdown_is_never_positive(call_tool) -> None:
    assert _performance(call_tool)["max_drawdown"] <= 0


def test_performance_sharpe_falls_as_the_risk_free_rate_rises(call_tool) -> None:
    assert _performance(call_tool)["sharpe"] > 0
    assert (
        _performance(call_tool, risk_free_annual=0.5)["sharpe"] < _performance(call_tool)["sharpe"]
    )


def test_performance_with_benchmark_adds_relative_measures(call_tool) -> None:
    payload = _performance(call_tool, benchmark=[r / 2 for r in _RETURNS])

    assert payload["beta"] == pytest.approx(2.0)
    assert payload["up_capture"] is not None


def test_performance_without_benchmark_leaves_relative_measures_empty(call_tool) -> None:
    payload = _performance(call_tool)

    assert payload["beta"] is None
    assert payload["information_ratio"] is None


def test_performance_rejects_mismatched_benchmark_length(call_tool) -> None:
    with pytest.raises(ArgsValidationError, match="same length"):
        _performance(call_tool, benchmark=[0.01])


def test_performance_rejects_total_loss_returns(call_tool) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(
            spec_named("compute_portfolio_performance"),
            {"returns": [0.1, -1.0, 0.1, 0.1, 0.1], "periods_per_year": 12},
        )


def test_performance_requires_periods_per_year(call_tool) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(spec_named("compute_portfolio_performance"), {"returns": _RETURNS})
