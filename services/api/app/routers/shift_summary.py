# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""'Tóm tắt ca' for the director: facts of one service day and the items still open now. No model involved."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import Depends, Query
from pydantic import BaseModel, Field

from app.core.authorization import internal_router, require_any_role
from app.core.business_time import service_date
from app.core.database import DbSession
from app.core.errors import AppError
from app.core.reason_codes import ReasonCode
from app.services import open_items, shift_summary_facts

router = internal_router(
    prefix="/api/v1/reports",
    tags=["reports"],
    dependencies=[Depends(require_any_role({"director", "qa", "approver"}))],
)


class BlockCount(BaseModel):
    reason_code: str
    label: str
    count: int


class ShiftSummaryOut(BaseModel):
    date: date
    receipts: int
    lots_received: int
    receipts_refused: int
    batches_started: int
    batches_finished: int
    samples_stored: int
    trucks_dispatched: int
    trucks_held: int
    trucks_disposed: int
    blocks_total: int
    blocks: list[BlockCount]
    incidents_opened: int
    incidents_contained: int
    incidents_closed: int
    coldchain_alerts: int


class OpenIncident(BaseModel):
    id: UUID
    code: str
    title: str
    opened_at: datetime
    stage: str
    stage_label: str


class OpenNotice(BaseModel):
    incident_code: str
    delivery_point: str
    customer_org: str
    issued_at: datetime = Field(description="When the notice was last issued; a changed notice is issued again")


class HeldTruck(BaseModel):
    code: str
    service_date: date
    meal_slot: str
    delivery_point: str


class OpenColdChainAlert(BaseModel):
    asset_name: str
    asset_code: str
    opened_at: datetime
    max_temp_c: Decimal


class OpenComplaint(BaseModel):
    code: str
    delivery_point: str
    created_at: datetime
    sla_due_at: datetime
    sla_breached: bool


class IncidentList(BaseModel):
    total: int
    items: list[OpenIncident]


class NoticeList(BaseModel):
    total: int
    items: list[OpenNotice]


class HeldTruckList(BaseModel):
    total: int
    items: list[HeldTruck]


class ColdChainAlertList(BaseModel):
    total: int
    items: list[OpenColdChainAlert]


class ComplaintList(BaseModel):
    total: int
    items: list[OpenComplaint]


class OpenItemsOut(BaseModel):
    incidents: IncidentList
    unacknowledged_notices: NoticeList
    held_trucks: HeldTruckList
    open_coldchain_alerts: ColdChainAlertList
    open_complaints: ComplaintList


def _facts(session: DbSession, day: date | None) -> dict:
    today = service_date()
    day = day or today
    if not today - timedelta(days=3660) <= day <= today + timedelta(days=1):  # 0001-01-01 overflowed the bounds
        raise AppError(422, ReasonCode.VALIDATION_ERROR, "Date out of range")
    return shift_summary_facts.build_summary_facts(session, day)


@router.get("/shift-summary", response_model=ShiftSummaryOut)
def shift_summary(session: DbSession, date: date | None = Query(None, description="Business date; default today")):
    return _facts(session, date)


@router.get("/open-items", response_model=OpenItemsOut)
def open_items_now(session: DbSession):
    """Current state, not tied to a day: each list is oldest first, capped, with its full count in `total`."""
    return open_items.build_open_items(session)
