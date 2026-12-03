# Copyright 2026 Tauric Research
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from pydantic import BaseModel

from trading_r1.contract.render import render, value
from trading_r1.contract.spec import Output, Series, hint, rendered, schema_of
from trading_r1.contract.units import Code, Count, Fraction, Money, Multiple, Number, Price


def _text(output: BaseModel) -> str:
    return render(output.model_dump(mode="json"), schema_of(type(output)))


def test_value_none_is_na() -> None:
    assert value(None, "money") == "n/a"


def test_value_formats_each_unit() -> None:
    assert value(0.187, "fraction") == "18.7%"
    assert value(4.25, "percent") == "4.25%"
    assert value(0.25, "points") == "+0.25pp"
    assert value(12.345, "multiple") == "12.35x"
    assert value(182.456, "price") == "182.46"
    assert value(1_500_000_000, "money") == "1.50B"
    assert value(2_500_000, "count") == "2.50M"


def test_value_booleans_are_words() -> None:
    assert value(True, "number") == "true"
    assert value(False, "number") == "false"


def test_value_arithmetic_noise_reads_as_zero() -> None:
    assert value(1e-15, "number") == "0"


def test_value_iso_timestamp_is_shortened() -> None:
    assert value("2026-01-02T15:30:00Z", "day") == "2026-01-02 15:30Z"
    assert value("2026-01-02", "day") == "2026-01-02"


def test_object_short_fields_share_one_line() -> None:
    class Out(Output):
        ticker: Code
        margin: Fraction
        revenue: Money

    assert _text(Out(ticker="AAPL", margin=0.25, revenue=2_000_000)) == (
        "ticker=AAPL | margin=25.0% | revenue=2.00M"
    )


def test_required_missing_measurement_is_na_but_optional_is_omitted() -> None:
    class Out(Output):
        required: Number
        optional: Number = None

    text = _text(Out(required=None))

    assert "required=n/a" in text
    assert "optional" not in text.replace("optional=", "!")  # absent entirely


def test_flat_records_render_as_a_table() -> None:
    class Row(BaseModel):
        name: Code
        pe: Multiple

    class Out(Output):
        rows: list[Row]

    text = _text(Out(rows=[Row(name="A", pe=10), Row(name="B", pe=20)]))

    assert text.splitlines() == ["rows: 2 rows", "name | pe", "A | 10.00x", "B | 20.00x"]


def test_long_table_shows_head_and_tail_with_omission_note() -> None:
    class Row(BaseModel):
        n: Count

    class Out(Output):
        rows: list[Row]

    text = _text(Out(rows=[Row(n=i) for i in range(30)]))

    assert "30 rows" in text
    assert "… 18 rows not shown" in text
    assert text.splitlines()[-1] == "29"


def test_series_renders_aligned_arrays_with_dates_down_the_rows() -> None:
    class Out(Series):
        dates: list[Code]
        close: list[Price]

    text = _text(Out(dates=["d1", "d2"], close=[1.5, 2.5]))

    assert text.splitlines() == ["2 rows", "dates | close", "d1 | 1.50", "d2 | 2.50"]


def test_short_list_of_scalars_is_inline() -> None:
    class Out(Output):
        xs: list[Number]

    assert _text(Out(xs=[1, 2.5])) == "xs: [1, 2.5]"


def test_hidden_field_is_named_with_its_size_only() -> None:
    class Out(Output):
        keep: Number
        big: list[Number] = hint(hidden=True)  # type: ignore[assignment]

    text = _text(Out(keep=1, big=[1, 2, 3]))

    assert "big: 3 items, not shown" in text
    assert "1.0" not in text.split("\n")[-1]


def test_then_hint_closes_the_text() -> None:
    class Out(Output):
        model_config = rendered(then="Next: do the thing.")
        a: Number

    assert _text(Out(a=1)).splitlines()[-1] == "Next: do the thing."
