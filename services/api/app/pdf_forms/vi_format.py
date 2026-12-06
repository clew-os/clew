# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Vietnamese wording and number style for the printed forms (comma decimal, no trailing zeros)."""

from decimal import ROUND_HALF_UP, Decimal

MEAL_SLOT_LABELS_VI = {"breakfast": "Bữa sáng", "lunch": "Bữa trưa", "dinner": "Bữa tối"}


def meal_slot_vi(slot: str) -> str:
    return MEAL_SLOT_LABELS_VI.get(slot, slot)


def number_vi(value: Decimal | int | float | str | None, max_decimals: int = 3) -> str:
    """'82.0' -> '82', '18.000' -> '18', '3.5' -> '3,5'; None -> an em dash. No thousands separator:
    amounts here are small and a '.' would read as thousands to a Vietnamese reader."""
    if value is None:
        return "—"
    quantum = Decimal(1).scaleb(-max_decimals)
    text = format(Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",")
