"""Unit tests for the fee function. No database needed."""
from decimal import Decimal

import pytest

from app.fees import calculate_fee


@pytest.mark.parametrize(
    "amount, expected",
    [
        (10.00, "2.00"),     # 3% = 0.30 -> minimum applies
        (50.00, "2.00"),     # 3% = 1.50 -> minimum applies
        (66.67, "2.00"),     # 3% = 2.0001 -> rounds to 2.00
        (100.00, "3.00"),
        (1000.00, "30.00"),
    ],
)
def test_expected_cases_from_brief(amount, expected):
    assert calculate_fee(amount) == Decimal(expected)


def test_minimum_fee_kicks_in_just_below_threshold():
    assert calculate_fee("66.00") == Decimal("2.00")  # 1.98 -> 2.00


def test_rounds_to_cents_half_up():
    assert calculate_fee("100.50") == Decimal("3.02")  # 3.015 -> 3.02 (not banker's 3.01)


def test_accepts_decimal_and_string_input():
    assert calculate_fee(Decimal("200")) == Decimal("6.00")
    assert calculate_fee("200") == Decimal("6.00")


@pytest.mark.parametrize("bad", [0, -5])
def test_rejects_non_positive_amounts(bad):
    with pytest.raises(ValueError):
        calculate_fee(bad)
