# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
from decimal import Decimal

import pytest

from app.pdf_forms.vi_format import meal_slot_vi, number_vi


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("82.0"), "82"),
        (Decimal("18.000"), "18"),
        (Decimal("3.500"), "3,5"),
        (Decimal("101.400"), "101,4"),
        (Decimal("0.125"), "0,125"),
        (255, "255"),
        (None, "—"),
    ],
)
def test_number_vi_uses_a_comma_and_drops_trailing_zeros(value, expected):
    assert number_vi(value) == expected


def test_number_vi_rounds_to_the_given_decimals():
    assert number_vi(Decimal("82.46"), 1) == "82,5"


def test_meal_slot_is_vietnamese_and_unknown_slots_pass_through():
    assert meal_slot_vi("lunch") == "Bữa trưa"
    assert meal_slot_vi("brunch") == "brunch"
