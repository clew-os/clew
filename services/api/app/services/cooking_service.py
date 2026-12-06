# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Mẫu 2: open a cooking batch, add inputs (lots or intermediate batches), finish under P2."""

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.core.audit_hash_chain import append_audit
from app.core.business_time import utcnow
from app.core.database import get_or_404
from app.core.errors import AppError
from app.core.principal import Principal
from app.core.reason_codes import ReasonCode
from app.models.cooking import BatchInput, CookingBatch, Dish
from app.models.enums import BatchStatus, LotStatus
from app.models.kitchen_and_customers import Kitchen
from app.models.supplier_and_lots import Ingredient, IngredientLot
from app.rules.cooking_rules import (
    FinishSnapshot,
    LotUseSnapshot,
    check_finish,
    check_input_is_intermediate,
    check_intermediate_use,
    check_lot_use,
)
from app.rules.rule_result import RuleResult
from app.rules.thresholds import load_thresholds
from app.schemas.kitchen_operations import BatchFinishIn, BatchIn, BatchInputIn
from app.services import lock_guard
from app.services.poka_yoke_logger import enforce


def _conflict(message: str) -> AppError:
    return AppError(409, ReasonCode.CONFLICT, message)


def create_batch(session: Session, principal: Principal, req: BatchIn) -> CookingBatch:
    dish = get_or_404(session, Dish, req.dish_id, "dish")
    kitchen = session.scalar(select(Kitchen).order_by(Kitchen.code).limit(1))
    prefix = f"B-{req.service_date.strftime('%Y%m%d')}-{req.meal_slot}-{dish.code}"
    same = session.scalar(select(func.count()).where(CookingBatch.batch_code.startswith(prefix)))
    batch = CookingBatch(
        kitchen_id=kitchen.id,
        dish_id=dish.id,
        batch_code=prefix if not same else f"{prefix}-{same + 1}",
        service_date=req.service_date,
        meal_slot=req.meal_slot,
        started_at=utcnow(),
        owner=principal.username,
        portions_planned=req.portions_planned,
        status=BatchStatus.COOKING,
    )
    session.add(batch)
    session.flush()
    append_audit(
        session,
        actor=principal.username,
        action="batch.started",
        entity_type="batch",
        entity_id=batch.id,
        payload={"code": batch.batch_code},
    )
    session.commit()
    return batch


def _assert_lot_has_enough(
    session: Session, principal: Principal, batch: CookingBatch, lot: IngredientLot, qty_kg
) -> None:
    """P2: the lot must still hold `qty_kg`. Runs under the lock-decision advisory lock taken by
    `assert_input_allowed`, so two inputs cannot both take the last kilograms of a lot."""
    used = session.scalar(select(func.coalesce(func.sum(BatchInput.qty_kg), 0)).where(BatchInput.lot_id == lot.id))
    snapshot = LotUseSnapshot(lot.lot_code, session.get(Ingredient, lot.ingredient_id).name, lot.qty_kg, used)
    enforce(session, check_lot_use(snapshot, qty_kg), principal, "batch", batch.id, {"input": f"lot:{lot.id}"})


def _assert_intermediate_has_enough(
    session: Session, principal: Principal, batch: CookingBatch, source: CookingBatch, qty_kg
) -> None:
    """P2: an intermediate (dish with no serving size, e.g. a broth) is produced in kg; inputs
    cannot take more than what is left of it. Same advisory lock as above."""
    used = session.scalar(
        select(func.coalesce(func.sum(BatchInput.qty_kg), 0)).where(BatchInput.input_batch_id == source.id)
    )
    result = check_intermediate_use(source.batch_code, Decimal(source.portions_produced or 0), used, qty_kg)
    enforce(session, result, principal, "batch", batch.id, {"input": f"batch:{source.id}"})


def add_input(session: Session, principal: Principal, batch_id: uuid.UUID, req: BatchInputIn) -> BatchInput:
    batch = get_or_404(session, CookingBatch, batch_id, "batch", for_update=True)
    if batch.status != BatchStatus.COOKING:
        raise _conflict("Batch is not cooking")
    if req.lot_id is not None:
        lot = get_or_404(session, IngredientLot, req.lot_id, "lot")
        if lot.status != LotStatus.IN_STOCK:
            raise _conflict("Lot is not in stock")
    else:
        source = get_or_404(session, CookingBatch, req.input_batch_id, "batch")
        if source.id == batch.id or source.status != BatchStatus.FINISHED:
            raise _conflict("Input batch must be another, finished batch")
        # Cooked food is not carried over to another service day (and lineage chains stay short).
        if source.service_date != batch.service_date:
            raise _conflict("Input batch must be cooked for the same service day")
        # A serving dish is counted in portions and goes on trucks, not into other dishes.
        is_intermediate = session.get(Dish, source.dish_id).portion_size_g == 0
        enforce(
            session,
            check_input_is_intermediate(source.batch_code, is_intermediate),
            principal,
            "batch",
            batch.id,
            {"input": f"batch:{source.id}"},
        )
    lock_guard.assert_input_allowed(session, principal, batch, req.lot_id, req.input_batch_id)
    if req.lot_id is not None:
        _assert_lot_has_enough(session, principal, batch, lot, req.qty_kg)
    else:
        _assert_intermediate_has_enough(session, principal, batch, source, req.qty_kg)

    row = BatchInput(
        batch_id=batch.id,
        lot_id=req.lot_id,
        input_batch_id=req.input_batch_id,
        qty_kg=req.qty_kg,
        added_by=principal.username,
        added_at=utcnow(),
    )
    session.add(row)
    session.flush()
    append_audit(
        session,
        actor=principal.username,
        action="batch.input_added",
        entity_type="batch",
        entity_id=batch.id,
        payload={"lot": req.lot_id, "input_batch": req.input_batch_id, "qty_kg": str(req.qty_kg)},
    )
    session.commit()
    return row


def remove_input(session: Session, principal: Principal, batch_id: uuid.UUID, input_id: uuid.UUID) -> None:
    """Take a wrong input line off a batch that is still cooking. Refused while the batch or anything
    upstream of it (the lot, the source batch) is locked: the line is evidence then. The kilograms
    become available again because the lot / intermediate rules sum the remaining inputs."""
    batch = get_or_404(session, CookingBatch, batch_id, "batch", for_update=True)
    if batch.status != BatchStatus.COOKING:
        raise _conflict("Batch is not cooking")
    row = session.scalar(select(BatchInput).where(BatchInput.id == input_id, BatchInput.batch_id == batch.id))
    if row is None:
        raise AppError(404, ReasonCode.NOT_FOUND, "This input is not part of this batch")
    lock_guard.assert_batch_not_locked(session, principal, batch)
    source_code = (
        session.get(IngredientLot, row.lot_id).lot_code
        if row.lot_id is not None
        else session.get(CookingBatch, row.input_batch_id).batch_code
    )
    qty_kg = row.qty_kg
    session.delete(row)
    append_audit(
        session,
        actor=principal.username,
        action="batch.input_removed",
        entity_type="batch",
        entity_id=batch.id,
        payload={"batch": batch.batch_code, "source": source_code, "qty_kg": str(qty_kg)},
    )
    session.commit()


def cancel_batch(session: Session, principal: Principal, batch_id: uuid.UUID) -> CookingBatch:
    """A batch started by mistake: only while cooking and with no inputs left (take them off first,
    so nothing that was really used disappears from the record)."""
    batch = get_or_404(session, CookingBatch, batch_id, "batch", for_update=True)
    if batch.status != BatchStatus.COOKING:
        raise _conflict("Batch is not cooking")
    if session.scalar(select(BatchInput.id).where(BatchInput.batch_id == batch.id).limit(1)) is not None:
        raise AppError(422, ReasonCode.VALIDATION_ERROR, "Gỡ hết nguyên liệu trước khi hủy mẻ.")
    batch.status = BatchStatus.DISCARDED
    append_audit(
        session,
        actor=principal.username,
        action="batch.cancelled",
        entity_type="batch",
        entity_id=batch.id,
        payload={"code": batch.batch_code},
    )
    session.commit()
    return batch


def finish_batch(session: Session, principal: Principal, batch_id: uuid.UUID, req: BatchFinishIn) -> CookingBatch:
    batch = get_or_404(session, CookingBatch, batch_id, "batch", for_update=True)
    if batch.status != BatchStatus.COOKING:
        raise _conflict("Batch is not cooking")
    has_inputs = session.scalar(select(BatchInput.id).where(BatchInput.batch_id == batch.id).limit(1))
    lock_guard.assert_batch_not_locked(session, principal, batch)
    now = utcnow()
    result = RuleResult()
    if has_inputs is None:  # traceability: a batch without inputs cannot be traced back to lots
        result.block("P2", ReasonCode.P2_MISSING_INPUTS, batch=batch.batch_code)
    result.extend(
        check_finish(FinishSnapshot(batch.batch_code, batch.started_at, now, req.core_temp_c), load_thresholds(session))
    )
    enforce(session, result, principal, "batch", batch.id, {"core_temp_c": str(req.core_temp_c)})

    batch.finished_at = now
    batch.core_temp_c = req.core_temp_c
    batch.portions_produced = req.portions_produced
    batch.status = BatchStatus.FINISHED
    append_audit(
        session,
        actor=principal.username,
        action="batch.finished",
        entity_type="batch",
        entity_id=batch.id,
        payload={"core_temp_c": str(req.core_temp_c), "portions": req.portions_produced},
    )
    session.commit()
    return batch


def list_inputs(session: Session, batch_id: uuid.UUID) -> list[dict]:
    """What went into a batch: lots (with ingredient) and intermediate batches (with dish)."""
    source = aliased(CookingBatch)
    rows = session.execute(
        select(BatchInput, IngredientLot.lot_code, Ingredient.name, source.batch_code, Dish.name)
        .outerjoin(IngredientLot, IngredientLot.id == BatchInput.lot_id)
        .outerjoin(Ingredient, Ingredient.id == IngredientLot.ingredient_id)
        .outerjoin(source, source.id == BatchInput.input_batch_id)
        .outerjoin(Dish, Dish.id == source.dish_id)
        .where(BatchInput.batch_id == batch_id)
        .order_by(BatchInput.added_at)
    ).all()
    return [
        {
            "id": row.id,
            "lot_id": row.lot_id,
            "lot_code": lot_code,
            "input_batch_id": row.input_batch_id,
            "input_batch_code": batch_code,
            "label": f"{lot_code} · {ingredient}" if lot_code else f"{batch_code} · {dish}",
            "qty_kg": row.qty_kg,
            "added_by": row.added_by,
            "added_at": row.added_at,
        }
        for row, lot_code, ingredient, batch_code, dish in rows
    ]
