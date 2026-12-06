# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Customer portal API (`customer_staff` only), scoped by the token's organizations."""

import uuid
from datetime import date, datetime, timedelta

from pydantic import BaseModel, Field

from app.core.authentication import CurrentPrincipal
from app.core.authorization import org_scope, portal_router
from app.core.business_time import service_date, utcnow
from app.core.database import DbSession
from app.schemas.incident import ComplaintIn, ComplaintOut
from app.services import customer_message, portal_queries

router = portal_router(prefix="/api/v1/portal", tags=["portal"])


class DeliveryItem(BaseModel):
    dish: str
    batch_code: str
    portions: int
    sample_sealed: bool


class DeliveryOut(BaseModel):
    id: uuid.UUID
    code: str
    delivery_point: str
    service_date: date
    meal_slot: str
    status: str
    dispatched_at: datetime | None
    delivered_at: datetime | None
    items: list[DeliveryItem]


class PortalComplaintIn(ComplaintIn):
    file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=5)


class PortalComplaintsOut(BaseModel):
    server_now: datetime
    complaints: list[ComplaintOut]


class KitchenMessageOut(BaseModel):
    """The kitchen's own words to customers, only after QA approved them. Who approved stays internal."""

    text: str
    approved_at: datetime


class NoticeOut(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    delivery_point_id: uuid.UUID
    content: dict
    audit_seq: int
    audit_hash: str
    created_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by: str | None
    kitchen_message: KitchenMessageOut | None = None

    model_config = {"from_attributes": True}


class PortalPointOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    code: str
    name: str


@router.get("/delivery-points", response_model=list[PortalPointOut])
def list_my_points(session: DbSession, principal: CurrentPrincipal):
    return portal_queries.my_delivery_points(session, org_scope(principal))


@router.get("/deliveries", response_model=list[DeliveryOut])
def list_deliveries(session: DbSession, principal: CurrentPrincipal, days: int = 3):
    last = service_date()
    first = last - timedelta(days=max(0, min(days, 31)) - 1)
    return portal_queries.deliveries(session, org_scope(principal), first, last)


@router.get("/complaints", response_model=PortalComplaintsOut)
def list_complaints(session: DbSession, principal: CurrentPrincipal):
    items = portal_queries.complaints(session, org_scope(principal))
    return PortalComplaintsOut(server_now=utcnow(), complaints=[ComplaintOut.model_validate(c) for c in items])


@router.post("/complaints", response_model=ComplaintOut, status_code=201)
def create_complaint(req: PortalComplaintIn, session: DbSession, principal: CurrentPrincipal):
    return portal_queries.create_complaint(session, principal, org_scope(principal), req, req.file_ids)


@router.get("/notices", response_model=list[NoticeOut])
def list_notices(session: DbSession, principal: CurrentPrincipal):
    notices = portal_queries.notices(session, org_scope(principal))
    messages = customer_message.approved_for(session, [n.incident_id for n in notices])
    rows = portal_queries.with_live_status(session, notices)
    for row in rows:
        message = messages.get(row["incident_id"])
        row["kitchen_message"] = KitchenMessageOut(**message) if message else None
    return rows


@router.post("/notices/{notice_id}/acknowledge", response_model=NoticeOut)
def acknowledge(notice_id: uuid.UUID, session: DbSession, principal: CurrentPrincipal):
    notice = portal_queries.acknowledge_notice(session, principal, org_scope(principal), notice_id)
    return portal_queries.with_live_status(session, [notice])[0]
