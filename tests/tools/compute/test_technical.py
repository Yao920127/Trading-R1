# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import pytest

from trading_r1.contract.args import ArgsValidationError
from trading_r1.tools.compute.technical.moving_average import (
    MovingAverageRequest,
    compute_moving_average,
)
from trading_r1.tools.compute.technical.rsi import RsiRequest, compute_rsi, rsi_series

from .helpers import spec_named


def test_rsi_of_a_pure_uptrend_is_one_hundred_and_overbought() -> None:
    result = compute_rsi(RsiRequest(closes=list(range(1, 20)), window=14))

    assert result["rsi"] == 100.0
    assert result["zone"] == "overbought"


def test_rsi_of_a_pure_downtrend_is_zero_and_oversold() -> None:
    result = compute_rsi(RsiRequest(closes=list(range(20, 1, -1)), window=14))

    assert result["rsi"] == pytest.approx(0.0)
    assert result["zone"] == "oversold"


def test_rsi_of_a_flat_series_is_fifty_and_neutral() -> None:
    result = compute_rsi(RsiRequest(closes=[10.0] * 20, window=14))

    assert result["rsi"] == 50.0
    assert result["zone"] == "neutral"


def test_rsi_series_aligns_to_closes_after_the_window() -> None:
    closes = [
        44,
        44.3,
        44.1,
        43.6,
        44.3,
        44.8,
        45.1,
        45.4,
        45.8,
        46.1,
        45.9,
        46.0,
        46.4,
        46.2,
        46.5,
    ]

    series = rsi_series(closes, 14)

    assert len(series) == len(closes) - 14
    assert all(0 <= v <= 100 for v in series)


def test_rsi_needs_window_plus_one_prices(call_tool) -> None:
    with pytest.raises(ArgsValidationError, match="at least window"):
        call_tool(spec_named("compute_technical_rsi"), {"closes": [1, 2, 3, 4, 5], "window": 14})


def test_moving_average_values_and_spread_for_a_rising_series() -> None:
    req = MovingAverageRequest(closes=list(range(1, 11)), short_window=2, long_window=5)

    result = compute_moving_average(req)

    assert result["sma_short"] == 9.5
    assert result["sma_long"] == 8.0
    assert result["spread"] == 1.5
    assert result["spread_pct"] == pytest.approx(1.5 / 8)
    assert result["short_above_long"] is True
    assert result["n_bars"] == 10


def test_moving_average_price_side_relative_to_each_average() -> None:
    req = MovingAverageRequest(closes=[10, 10, 10, 10, 10, 5], short_window=2, long_window=5)

    result = compute_moving_average(req)

    assert result["price_vs_short"] == "below"
    assert result["price_vs_long"] == "below"


@pytest.mark.parametrize(
    "args",
    [
        {"closes": [1, 2, 3, 4, 5, 6], "short_window": 5, "long_window": 5},
        {"closes": [1, 2, 3], "short_window": 2, "long_window": 5},
    ],
    ids=["short-not-less-than-long", "too-few-prices"],
)
def test_moving_average_rejects_bad_windows(call_tool, args) -> None:
    with pytest.raises(ArgsValidationError):
        call_tool(spec_named("compute_technical_moving_average"), args)


def test_every_technical_tool_runs_on_a_long_price_series(call_tool) -> None:
    closes = [100 + (i % 7) * 1.5 + i * 0.3 for i in range(260)]
    tools = [
        "compute_technical_rsi",
        "compute_technical_macd",
        "compute_technical_bollinger",
        "compute_technical_moving_average",
        "compute_technical_momentum",
    ]

    results = [call_tool(spec_named(name), {"closes": closes}) for name in tools]

    assert all(result.text for result in results)
