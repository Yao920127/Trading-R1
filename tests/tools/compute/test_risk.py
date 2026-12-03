# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import math

import pytest

from trading_r1.contract.args import ArgsValidationError
from trading_r1.contract.spec import ToolError
from trading_r1.tools.compute.risk.beta import compute_beta
from trading_r1.tools.compute.risk.correlation import compute_correlation
from trading_r1.tools.compute.risk.drawdown import (
    DrawdownRequest,
    compute_drawdown,
    drawdown_episodes,
    max_drawdown,
    wealth_index,
)
from trading_r1.tools.compute.risk.var import compute_var
from trading_r1.tools.compute.risk.volatility import ewma_variance, realized_vol

from .helpers import spec_named

_PRICES = [100, 102, 101, 105, 103, 108, 107, 111, 109, 115, 112, 118]


def test_wealth_index_compounds_returns_from_one() -> None:
    assert wealth_index([0.1, -0.1]) == pytest.approx([1.0, 1.1, 0.99])


def test_drawdown_episode_depth_and_recovery() -> None:
    episodes, current, underwater = drawdown_episodes([100, 120, 60, 90, 130])

    assert len(episodes) == 1
    assert episodes[0]["depth"] == pytest.approx(-0.5)
    assert (episodes[0]["peak_idx"], episodes[0]["trough_idx"]) == (1, 2)
    assert episodes[0]["recovery_idx"] == 4
    assert current == 0
    assert underwater == 2


def test_open_drawdown_has_no_recovery_and_is_current() -> None:
    episodes, current, _ = drawdown_episodes([100, 80])

    assert episodes[0]["recovery_idx"] is None
    assert episodes[0]["periods_to_recover"] is None
    assert current == pytest.approx(-0.2)


def test_monotonic_rise_has_no_drawdown() -> None:
    assert max_drawdown([1, 2, 3]) == 0.0


def test_compute_drawdown_from_returns_matches_closes() -> None:
    from_closes = compute_drawdown(DrawdownRequest(closes=[100, 90, 99]))
    from_returns = compute_drawdown(DrawdownRequest(returns=[-0.1, 0.1]))

    assert from_returns["max_drawdown"] == pytest.approx(from_closes["max_drawdown"])
    assert from_returns["n_periods"] == 2


def test_compute_drawdown_labels_episode_with_dates() -> None:
    req = DrawdownRequest(closes=[100, 50, 100], dates=["a", "b", "c"])

    worst = compute_drawdown(req)["max_drawdown_episode"]

    assert (worst["peak_date"], worst["trough_date"], worst["recovery_date"]) == ("a", "b", "c")


@pytest.mark.parametrize(
    "args",
    [
        {},
        {"closes": [1, 2], "returns": [0.1]},
        {"closes": [1, 2], "dates": ["only-one"]},
        {"returns": [0.1], "dates": ["a"]},
        {"returns": [-1.0]},
    ],
    ids=["neither", "both", "dates-length", "dates-without-closes", "total-loss-return"],
)
def test_drawdown_rejects_bad_inputs(call_tool, args) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(spec_named("compute_risk_drawdown"), args)


def test_var_expected_shortfall_is_at_least_var() -> None:
    result = compute_var(_PRICES, 0.9, 1)

    assert result["historical_es_pct"] >= result["historical_var_pct"] >= 0
    assert result["parametric_es_pct"] >= result["parametric_var_pct"] >= 0
    assert result["n_obs"] == len(_PRICES) - 1


def test_var_scales_with_square_root_of_horizon() -> None:
    one = compute_var(_PRICES, 0.95, 1)
    four = compute_var(_PRICES, 0.95, 4)

    assert four["historical_var_pct"] == pytest.approx(2 * one["historical_var_pct"])


def test_var_never_reports_a_negative_loss_for_a_rising_series() -> None:
    result = compute_var([100, 101, 102, 103, 104, 105], 0.95, 1)

    assert result["historical_var_pct"] == 0.0


def test_var_requires_enough_prices(call_tool) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(spec_named("compute_risk_var"), {"closes": [1, 2, 3]})


def test_var_rejects_non_positive_prices(call_tool) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(spec_named("compute_risk_var"), {"closes": [1, 2, 0, 3, 4]})


def test_realized_vol_of_constant_growth_is_zero() -> None:
    per, annual = realized_vol([100, 110, 121], 252)

    assert per == pytest.approx(0, abs=1e-12)
    assert annual == pytest.approx(0, abs=1e-12)


def test_realized_vol_annualizes_by_square_root_of_periods() -> None:
    per, annual = realized_vol([100, 110, 99, 108, 97], 252)

    assert annual == pytest.approx(per * math.sqrt(252))


def test_realized_vol_needs_three_prices() -> None:
    assert realized_vol([100, 101], 252) == (None, None)


def test_ewma_variance_of_constant_returns_stays_constant() -> None:
    variances = ewma_variance([0.01] * 5, 0.94)

    assert all(v == pytest.approx(variances[0]) for v in variances)


def test_correlation_of_proportional_series_is_one_and_symmetric() -> None:
    result = compute_correlation(
        {"A": [10, 11, 10.5, 12, 11.5], "B": [20, 22, 21, 24, 23]},
    )

    assert result["matrix"]["A"]["B"] == pytest.approx(1.0)
    assert result["matrix"]["A"]["B"] == result["matrix"]["B"]["A"]
    assert result["matrix"]["A"]["A"] == pytest.approx(1.0)
    assert result["n_obs"] == 4


def test_correlation_with_a_constant_series_is_none_not_an_error() -> None:
    result = compute_correlation({"A": [10, 11, 12, 13, 14], "FLAT": [5, 5, 5, 5, 5]})

    assert result["matrix"]["A"]["FLAT"] is None


def test_correlation_rejects_single_series(call_tool) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(spec_named("compute_risk_correlation"), {"series": {"A": [1, 2, 3, 4, 5]}})


def test_beta_of_series_against_itself_is_one() -> None:
    result = compute_beta(_PRICES, _PRICES)

    assert result["beta"] == pytest.approx(1.0)
    assert result["correlation"] == pytest.approx(1.0)
    assert result["adjusted_beta"] == pytest.approx(1.0)


def test_beta_of_double_leverage_is_two() -> None:
    bench_returns = [0.01, -0.02, 0.015, 0.03, -0.01, 0.005]
    bench = [100.0]
    asset = [100.0]
    for r in bench_returns:
        bench.append(bench[-1] * (1 + r))
        asset.append(asset[-1] * (1 + 2 * r))

    assert compute_beta(asset, bench)["beta"] == pytest.approx(2.0)


def test_beta_against_flat_benchmark_is_undefined() -> None:
    result = compute_beta(_PRICES, [100.0] * len(_PRICES))

    assert result["beta"] is None
    assert result["adjusted_beta"] is None


def test_beta_with_too_little_overlap_is_a_tool_error() -> None:
    with pytest.raises(ToolError, match="overlapping"):
        compute_beta([1.0, 2.0], [1.0, 2.0])
