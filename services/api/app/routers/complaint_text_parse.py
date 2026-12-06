# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""'AI điền sẵn' for the complaint intake form: suggestions only, nothing is saved."""

import uuid
from datetime import date

from fastapi import Depends
from pydantic import BaseModel, Field

from app.core.authorization import internal_router, require_any_role
from app.core.database import DbSession
from app.core.errors import AppError
from app.core.reason_codes import ReasonCode
from app.core.settings import get_settings
from app.models.enums import MealSlot
from app.services import complaint_text_parse

router = internal_router(
    prefix="/api/v1/complaints", tags=["complaints"], dependencies=[Depends(require_any_role({"cskh", "qa"}))]
)


class ParseTextIn(BaseModel):
    text: str = Field(min_length=3, max_length=4000)


class ParseTextOut(BaseModel):
    delivery_point_id: uuid.UUID | None
    service_date: date | None
    meal_slot: MealSlot | None
    affected_count: int | None
    missing_fields: list[str] = Field(description="Form fields the model could not fill (or filled invalidly)")
    model: str
    ai_used: bool = True


@router.post("/parse-text", response_model=ParseTextOut)
def parse_text(req: ParseTextIn, session: DbSession) -> ParseTextOut:
    s = get_settings()
    suggestion = complaint_text_parse.suggest(session, req.text, s)
    if suggestion is None:
        raise AppError(503, ReasonCode.AI_UNAVAILABLE, "AI chưa bật hoặc không trả lời - điền tay")
    return ParseTextOut(
        delivery_point_id=suggestion.delivery_point_id,
        service_date=suggestion.service_date,
        meal_slot=suggestion.meal_slot,
        affected_count=suggestion.affected_count,
        missing_fields=suggestion.missing,
        model=s.llm_model,
    )
