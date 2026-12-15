from decimal import Decimal

import pytest

from app.services.wins import WinAmountError, parse_won_amount


@pytest.mark.parametrize("raw,want", [
    ("1000", Decimal("1000.00")),
    ("$1,500", Decimal("1500.00")),
    (2500, Decimal("2500.00")),
    ("750.5", Decimal("750.50")),
])
def test_parses_amounts(raw, want):
    assert parse_won_amount(raw) == want


@pytest.mark.parametrize("raw", [None, "", "  "])
def test_blank_means_not_given(raw):
    assert parse_won_amount(raw) is None


@pytest.mark.parametrize("raw", ["0", "-5", "abc", "1e9", "nan", "600000", True])
def test_rejects_bad_amounts(raw):
    with pytest.raises(WinAmountError):
        parse_won_amount(raw)
