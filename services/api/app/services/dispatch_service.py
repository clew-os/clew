# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Shipments: create, add batches, record Mẫu 3, dispatch under P3 + lock guard."""

import uuid
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.audit_hash_chain import append_audit
from app.core.business_time import utcnow
from app.core.database import get_or_404
from app.core.errors import AppError
from app.core.principal import Principal
from app.core.reason_codes import ReasonCode
from app.models.cooking import CookingBatch, Dish, PortionCheck
from app.models.enums import BatchStatus, ShipmentStatus
from app.models.kitchen_and_customers import DeliveryPoint, Kitchen
from app.models.shipment import Shipment, ShipmentItem
from app.rules.dispatch_rules import check_dispatch, check_portions_available
from app.rules.rule_result import RuleResult
from app.rules.thresholds import load_thresholds
from app.schemas.kitchen_operations import PortionCheckIn
from app.schemas.shipment_schemas import ShipmentIn, ShipmentItemIn
from app.services import lock_guard
from app.services.dispatch_snapshot import build_dispatch_snapshot
from app.services.poka_yoke_logger import enforce

OPEN_STATUSES = (ShipmentStatus.PLANNED, ShipmentStatus.READY)


def _conflict(message: str) -> AppError:
    return AppError(409, ReasonCode.CONFLICT, message)


def create_shipment(session: Session, principal: Principal, req: ShipmentIn) -> Shipment:
    point = get_or_404(session, DeliveryPoint, req.delivery_point_id, "delivery point")
    kitchen = session.scalar(select(Kitchen).order_by(Kitchen.code).limit(1))
    prefix = f"SHP-{req.service_date.strftime('%Y%m%d')}-{req.meal_slot}-{point.code}"
    # First free code: PREFIX, PREFIX-2, ... (a deleted truck leaves a gap, so counting would collide).
    taken = set(session.scalars(select(Shipment.code).where(Shipment.code.startswith(prefix))))
    code, n = prefix, 1
    while code in taken:
        n += 1
        code = f"{prefix}-{n}"
    shipment = Shipment(
        kitchen_id=kitchen.id,
        code=code,
        delivery_point_id=point.id,
        vehicle_asset_id=req.vehicle_asset_id,
        service_date=req.service_date,
        meal_slot=req.meal_slot,
    )
    session.add(shipment)
    session.flush()
    append_audit(
        session,
        actor=principal.username,
        action="shipment.created",
        entity_type="shipment",
        entity_id=shipment.id,
        payload={"code": shipment.code},
    )
    session.commit()
    return shipment


def add_item(session: Session, principal: Principal, shipment_id: uuid.UUID, req: ShipmentItemIn) -> ShipmentItem:
    shipment = get_or_404(session, Shipment, shipment_id, "shipment")
    batch = get_or_404(session, CookingBatch, req.batch_id, "batch")
    if batch.status != BatchStatus.FINISHED:
        raise _conflict("Only finished batches can be shipped")
    if session.get(Dish, batch.dish_id).portion_size_g == 0:
        # An intermediate (e.g. a broth) goes into other dishes; it is on no customer's menu.
        intermediate = RuleResult()
        intermediate.block("P3", ReasonCode.P3_DISH_NOT_IN_MENU, batch=batch.batch_code)
        enforce(session, intermediate, principal, "shipment", shipment.id)
    lock_guard.assert_dispatchable(session, principal, shipment, extra_batch=batch.id)
    if shipment.status not in OPEN_STATUSES:
        raise _conflict(f"Shipment is {shipment.status}")
    # Under the advisory lock taken by assert_dispatchable, so two trucks cannot both take the last portions.
    on_trucks = session.scalar(
        select(func.coalesce(func.sum(ShipmentItem.portions), 0)).where(ShipmentItem.batch_id == batch.id)
    )
    produced = batch.portions_produced or batch.portions_planned
    enforce(
        session,
        check_portions_available(batch.batch_code, req.portions, produced, int(on_trucks)),
        principal,
        "shipment",
        shipment.id,
    )
    item = ShipmentItem(shipment_id=shipment.id, batch_id=batch.id, portions=req.portions)
    session.add(item)
    session.flush()
    append_audit(
        session,
        actor=principal.username,
        action="shipment.item_added",
        entity_type="shipment",
        entity_id=shipment.id,
        payload={"batch": batch.batch_code, "portions": req.portions},
    )
    session.commit()
    return item


def _editable_shipment(session: Session, principal: Principal, shipment_id: uuid.UUID) -> Shipment:
    """A truck that has not left and is not held. Held food is never released, only disposed of, so
    changing a held truck would be a way around the lock."""
    shipment = get_or_404(session, Shipment, shipment_id, "shipment")
    lock_guard.serialize_lock_decisions(session)  # a lock decided now cannot miss this truck
    session.refresh(shipment, with_for_update=True)
    if shipment.status == ShipmentStatus.HELD:
        held = RuleResult()
        held.block("P3", ReasonCode.P3_SHIPMENT_HELD, shipment=shipment.code)
        enforce(session, held, principal, "shipment", shipment.id)
    if shipment.status not in OPEN_STATUSES:
        raise _conflict(f"Shipment is {shipment.status}")
    return shipment


def remove_item(session: Session, principal: Principal, shipment_id: uuid.UUID, batch_id: uuid.UUID) -> None:
    """Take a batch off a truck put there by mistake. Its Mẫu 3 for this truck goes too: if the batch
    is put back, the portions are checked again."""
    shipment = _editable_shipment(session, principal, shipment_id)
    item = session.scalar(
        select(ShipmentItem).where(ShipmentItem.shipment_id == shipment.id, ShipmentItem.batch_id == batch_id)
    )
    if item is None:
        raise AppError(404, ReasonCode.NOT_FOUND, "This batch is not on this shipment")
    batch_code = session.get(CookingBatch, batch_id).batch_code
    session.delete(item)
    session.execute(
        delete(PortionCheck).where(PortionCheck.shipment_id == shipment.id, PortionCheck.batch_id == batch_id)
    )
    append_audit(
        session,
        actor=principal.username,
        action="shipment.item_removed",
        entity_type="shipment",
        entity_id=shipment.id,
        payload={"batch": batch_code, "portions": item.portions},
    )
    session.commit()


def delete_shipment(session: Session, principal: Principal, shipment_id: uuid.UUID) -> None:
    """Delete a truck created by mistake: it must not have left, not be held, and be empty."""
    shipment = _editable_shipment(session, principal, shipment_id)
    if session.scalar(select(func.count()).select_from(ShipmentItem).where(ShipmentItem.shipment_id == shipment.id)):
        raise _conflict("Take every batch off the truck first")
    session.execute(delete(PortionCheck).where(PortionCheck.shipment_id == shipment.id))
    session.delete(shipment)
    append_audit(
        session,
        actor=principal.username,
        action="shipment.deleted",
        entity_type="shipment",
        entity_id=shipment.id,
        payload={"shipment": shipment.code},
    )
    session.commit()


def record_portion_check(session: Session, principal: Principal, req: PortionCheckIn) -> PortionCheck:
    shipment = get_or_404(session, Shipment, req.shipment_id, "shipment")
    if shipment.status == ShipmentStatus.DISPOSED:
        blocked = RuleResult()
        blocked.block("P3", ReasonCode.P3_SHIPMENT_DISPOSED, shipment=shipment.code)
        enforce(session, blocked, principal, "shipment", shipment.id)
    # Same lock and row lock as dispatch: a failed check cannot land just after dispatch read a passing one.
    # A held truck never leaves and one that left cannot be checked any more, so neither takes a Mẫu 3.
    shipment = _editable_shipment(session, principal, shipment.id)
    item = session.scalar(
        select(ShipmentItem).where(ShipmentItem.shipment_id == req.shipment_id, ShipmentItem.batch_id == req.batch_id)
    )
    if item is None:
        raise AppError(422, ReasonCode.VALIDATION_ERROR, "Batch is not on this shipment")
    check = PortionCheck(
        batch_id=req.batch_id,
        shipment_id=req.shipment_id,
        checked_at=utcnow(),
        checked_by=principal.username,
        portions=req.portions,
        menu_match=req.menu_match,
        sensory_ok=req.sensory_ok,
        note=req.note,
    )
    session.add(check)
    session.flush()
    append_audit(
        session,
        actor=principal.username,
        action="portion_check.recorded",
        entity_type="shipment",
        entity_id=req.shipment_id,
        payload={"batch": req.batch_id, "portions": req.portions},
    )
    session.commit()
    return check


def dispatch(session: Session, principal: Principal, shipment_id: uuid.UUID) -> Shipment:
    shipment = get_or_404(session, Shipment, shipment_id, "shipment")
    lock_guard.assert_dispatchable(session, principal, shipment)
    if shipment.status not in OPEN_STATUSES:
        raise _conflict(f"Shipment is {shipment.status}")
    result = check_dispatch(build_dispatch_snapshot(session, shipment), load_thresholds(session), utcnow())
    enforce(session, result, principal, "shipment", shipment.id)
    shipment.status = ShipmentStatus.DISPATCHED
    shipment.dispatched_at = utcnow()
    shipment.dispatched_by = principal.username
    append_audit(
        session,
        actor=principal.username,
        action="shipment.dispatched",
        entity_type="shipment",
        entity_id=shipment.id,
        payload={"code": shipment.code},
    )
    session.commit()
    return shipment


def shipment_view(session: Session, shipment: Shipment) -> dict:
    """Shipment with items and what P3 would block right now (empty list = ready to go)."""
    point = session.get(DeliveryPoint, shipment.delivery_point_id)
    snapshot = build_dispatch_snapshot(session, shipment)
    blockers = []
    if shipment.status in (*OPEN_STATUSES, ShipmentStatus.HELD, ShipmentStatus.DISPOSED):
        blockers = check_dispatch(snapshot, load_thresholds(session), utcnow()).violations
    items = session.execute(
        select(ShipmentItem, CookingBatch.batch_code).join(CookingBatch).where(ShipmentItem.shipment_id == shipment.id)
    ).all()
    form3 = {i.batch_code: i.form3_done for i in snapshot.items}
    return {
        "id": shipment.id,
        "code": shipment.code,
        "delivery_point_id": shipment.delivery_point_id,
        "delivery_point": point.name,
        "service_date": shipment.service_date,
        "meal_slot": shipment.meal_slot,
        "status": shipment.status,
        "dispatched_at": shipment.dispatched_at,
        "disposed_at": shipment.disposed_at,
        "disposed_by": shipment.disposed_by,
        "disposal_reason": shipment.disposal_reason,
        "items": [
            {"batch_id": i.batch_id, "batch_code": code, "portions": i.portions, "form3_done": form3.get(code, False)}
            for i, code in items
        ],
        "blockers": [f.as_dict() for f in blockers],
    }


def list_shipments(session: Session, day: date, meal_slot: str | None) -> list[dict]:
    query = select(Shipment).where(Shipment.service_date == day)
    if meal_slot:
        query = query.where(Shipment.meal_slot == meal_slot)
    return [shipment_view(session, s) for s in session.scalars(query.order_by(Shipment.code))]
