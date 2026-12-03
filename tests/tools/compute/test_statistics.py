# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import math

import pytest

from trading_r1.contract.args import ArgsValidationError
from trading_r1.tools.compute.statistics.descriptive import describe

from .helpers import spec_named


def test_describe_one_to_five_matches_known_moments() -> None:
    result = describe([1, 2, 3, 4, 5])

    assert result["n"] == 5
    assert result["mean"] == 3
    assert result["median"] == 3
    assert result["min"] == 1
    assert result["max"] == 5
    assert result["range"] == 4
    assert result["std_sample"] == pytest.approx(math.sqrt(2.5))
    assert result["std_population"] == pytest.approx(math.sqrt(2.0))
    assert result["iqr"] == pytest.approx(2.0)
    assert result["skewness"] == pytest.approx(0.0)


def test_describe_order_of_input_does_not_matter() -> None:
    assert describe([5, 1, 4, 2, 3]) == describe([1, 2, 3, 4, 5])


def test_describe_constant_series_has_no_shape_statistics() -> None:
    result = describe([2.0, 2.0, 2.0])

    assert result["skewness"] is None
    assert result["excess_kurtosis"] is None
    assert result["std_sample"] == 0


def test_describe_zero_mean_has_no_coefficient_of_variation() -> None:
    assert describe([-1.0, 0.0, 1.0])["coefficient_of_variation"] is None


def test_describe_right_skewed_series_has_positive_skewness() -> None:
    assert describe([1, 1, 1, 2, 10])["skewness"] > 0


def test_descriptive_tool_rejects_too_short_and_non_finite_series(call_tool) -> None:
    spec = spec_named("compute_statistics_descriptive")

    with pytest.raises(ArgsValidationError):
        call_tool(spec, {"data": [1.0]})
    with pytest.raises(ArgsValidationError):
        call_tool(spec, {"data": [1.0, 2.0, float("nan")]})


def test_descriptive_tool_text_labels_each_statistic(call_tool) -> None:
    result = call_tool(spec_named("compute_statistics_descriptive"), {"data": [1, 2, 3, 4, 5]})

    assert "mean=3" in result.text
