# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""P2: finishing a cooking batch needs start/finish times and a core temperature
at or above `core_temp_min_c`. A lot, or an intermediate batch (kg), cannot give more than
what is left of it."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.core.reason_codes import ReasonCode as RC
from app.rules.rule_result import RuleResult
from app.rules.thresholds import Thresholds


@dataclass(frozen=True)
class FinishSnapshot:
    batch_code: str
    started_at: datetime | None
    finished_at: datetime | None
    core_temp_c: Decimal | None


def check_finish(batch: FinishSnapshot, th: Thresholds) -> RuleResult:
    r = RuleResult()
    if batch.started_at is None or batch.finished_at is None or batch.finished_at < batch.started_at:
        r.block("P2", RC.P2_MISSING_TIMESTAMPS, batch=batch.batch_code)
    minimum = th.get("core_temp_min_c")
    if batch.core_temp_c is None or batch.core_temp_c < minimum:
        r.block(
            "P2",
            RC.P2_CORE_TEMP_BELOW_MIN,
            batch=batch.batch_code,
            measured=str(batch.core_temp_c) if batch.core_temp_c is not None else None,
            limit=str(minimum),
            **th.basis("core_temp_min_c"),
        )
    return r


@dataclass(frozen=True)
class LotUseSnapshot:
    lot_code: str
    ingredient: str
    received_kg: Decimal
    used_kg: Decimal  # already recorded as input of any batch


def check_lot_use(lot: LotUseSnapshot, qty_kg: Decimal) -> RuleResult:
    """Block taking more from a lot than is left of it (received minus already used)."""
    r = RuleResult()
    remaining = max(lot.received_kg - lot.used_kg, Decimal(0))
    if qty_kg > remaining:
        r.block(
            "P2",
            RC.P2_LOT_QTY_EXCEEDED,
            ingredient=lot.ingredient,
            lot=lot.lot_code,
            requested_kg=str(qty_kg),
            received_kg=str(lot.received_kg),
            used_kg=str(lot.used_kg),
            remaining_kg=str(remaining),
        )
    return r


def check_intermediate_use(batch_code: str, produced_kg: Decimal, used_kg: Decimal, qty_kg: Decimal) -> RuleResult:
    """Same for an intermediate batch (e.g. a broth), whose produced amount is in kilograms."""
    r = RuleResult()
    remaining = max(produced_kg - used_kg, Decimal(0))
    if qty_kg > remaining:
        r.block(
            "P2",
            RC.P2_INTERMEDIATE_QTY_EXCEEDED,
            batch=batch_code,
            requested_kg=str(qty_kg),
            produced_kg=str(produced_kg),
            used_kg=str(used_kg),
            remaining_kg=str(remaining),
        )
    return r


def check_input_is_intermediate(batch_code: str, is_intermediate: bool) -> RuleResult:
    """Only an intermediate (kg, e.g. a broth) can be an input; a serving dish (portions) cannot."""
    r = RuleResult()
    if not is_intermediate:
        r.block("P2", RC.P2_INPUT_NOT_INTERMEDIATE, batch=batch_code)
    return r
