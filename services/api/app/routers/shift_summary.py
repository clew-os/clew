# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""'Tóm tắt ca' for the director: facts of one service day, plus an optional AI-worded paragraph."""

from datetime import date, timedelta

from fastapi import Depends, Query
from pydantic import BaseModel

from app.core.authorization import internal_router, require_any_role
from app.core.business_time import service_date
from app.core.database import DbSession
from app.core.errors import AppError
from app.core.reason_codes import ReasonCode
from app.core.settings import get_settings
from app.services import shift_summary_draft, shift_summary_facts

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


class ShiftDraftOut(BaseModel):
    text: str
    model: str  # 'template' when the paragraph was built by code
    ai_used: bool


def _facts(session: DbSession, day: date | None) -> dict:
    today = service_date()
    day = day or today
    if not today - timedelta(days=3660) <= day <= today + timedelta(days=1):  # 0001-01-01 overflowed the bounds
        raise AppError(422, ReasonCode.VALIDATION_ERROR, "Date out of range")
    return shift_summary_facts.build_summary_facts(session, day)


@router.get("/shift-summary", response_model=ShiftSummaryOut)
def shift_summary(session: DbSession, date: date | None = Query(None, description="Business date; default today")):
    return _facts(session, date)


@router.post("/shift-summary/draft", response_model=ShiftDraftOut)
def shift_summary_draft_text(
    session: DbSession, date: date | None = Query(None, description="Business date; default today")
):
    facts = _facts(session, date)
    session.commit()  # give the pooled connection back before the slow model call
    text, model = shift_summary_draft.draft_summary(facts, get_settings())
    return ShiftDraftOut(text=text, model=model, ai_used=model != "template")
