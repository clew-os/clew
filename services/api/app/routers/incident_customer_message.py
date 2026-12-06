# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""The kitchen's message to each notified customer: draft (AI or template), edit, approve (QA), per notice.

One message per recall notice, so per incident and delivery point. Drafting is synchronous (one short
local-model call, template on any problem). Only the approved text reaches that customer, under its own
notice, and only while the notice is unchanged since the text was written. Approval is written to the
audit chain with the text and its hash.
"""

import hashlib
import uuid
from datetime import datetime

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.audit_hash_chain import append_audit
from app.core.authentication import CurrentPrincipal
from app.core.authorization import internal_router, require_any_role
from app.core.business_time import utcnow
from app.core.database import DbSession, get_or_404
from app.core.errors import AppError, not_found
from app.core.reason_codes import ReasonCode
from app.core.settings import get_settings
from app.models.incident import Incident, RecallNotice
from app.models.kitchen_and_customers import CustomerOrg, DeliveryPoint
from app.services import customer_message

router = internal_router(
    prefix="/api/v1/incidents", tags=["customer message"], dependencies=[Depends(require_any_role({"qa"}))]
)


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    content_basis: str = Field(
        min_length=64,
        max_length=64,
        description="`content_basis` of the notice when QA started editing: 409 if the notice changed since",
    )


class ApproveIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000, description="The draft text QA read; 409 if it changed since")


class DishPortions(BaseModel):
    dish: str
    portions: int


class MealOut(BaseModel):
    date: str = Field(description="dd/mm/yyyy")
    meal: str
    action: str = Field(description="'recall' (delivered, being recalled) or 'hold' (kept at the kitchen)")
    dishes: list[DishPortions]


class PointMessageOut(BaseModel):
    notice_id: uuid.UUID
    delivery_point: str
    customer: str
    acknowledged_at: datetime | None
    meals: list[MealOut] = Field(description="What this customer's notice says, which the message must cover")
    draft: str | None
    draft_model: str | None = Field(
        description="'template' when no AI text was used, 'qa' once QA edited it; else the model name"
    )
    content_basis: str = Field(description="sha256 of the notice as it is now; an edit sends it back")
    draft_current: bool = Field(description="The draft was written for the notice as it is now")
    approved: str | None
    approved_by: str | None
    approved_at: datetime | None
    approved_shown: bool = Field(description="The customer sees the approved text (the notice is unchanged since)")


def _out(session: DbSession, notice: RecallNotice) -> PointMessageOut:
    facts = customer_message.build_facts(session, notice)
    now = customer_message.basis(notice.content)
    return PointMessageOut(
        notice_id=notice.id,
        delivery_point=facts["customer"],
        customer=session.get(CustomerOrg, notice.customer_org_id).name,
        acknowledged_at=notice.acknowledged_at,
        meals=[
            MealOut(
                date=m["date"],
                meal=m["meal"],
                action=m["action"],
                dishes=[DishPortions(dish=d, portions=n) for d, n in m["dishes"]],
            )
            for m in facts["meals"]
        ],
        draft=notice.message_draft,
        draft_model=notice.message_model,
        content_basis=now,
        draft_current=notice.message_draft is not None and notice.message_draft_basis == now,
        approved=notice.message_final,
        approved_by=notice.message_approved_by,
        approved_at=notice.message_approved_at,
        approved_shown=customer_message.shown(notice) is not None,
    )


def _notice(session: DbSession, incident_id: uuid.UUID, notice_id: uuid.UUID, for_update=False) -> RecallNotice:
    query = select(RecallNotice).where(RecallNotice.id == notice_id, RecallNotice.incident_id == incident_id)
    if for_update:
        # Sessions keep loaded rows after a commit: re-read the locked row, or a write equal to the stale
        # value would be skipped and the basis written by someone else meanwhile would stay.
        query = query.with_for_update().execution_options(populate_existing=True)
    notice = session.scalar(query)
    if notice is None:
        raise not_found("notice")
    return notice


def _refuse_other_customers(session: DbSession, notice: RecallNotice, text: str) -> None:
    found = customer_message.other_customer_names(session, notice, text)
    if found:
        raise AppError(
            422,
            ReasonCode.VALIDATION_ERROR,
            f"Lời nhắn chỉ gửi cho khách hàng này: bỏ tên {', '.join(found)}",
            details={"names": found},
        )


@router.get("/{incident_id}/customer-messages", response_model=list[PointMessageOut])
def list_messages(incident_id: uuid.UUID, session: DbSession):
    get_or_404(session, Incident, incident_id, "incident")
    notices = session.scalars(
        select(RecallNotice)
        .join(DeliveryPoint, DeliveryPoint.id == RecallNotice.delivery_point_id)
        .where(RecallNotice.incident_id == incident_id)
        .order_by(DeliveryPoint.code)
    ).all()
    return [_out(session, n) for n in notices]


@router.post("/{incident_id}/customer-messages/{notice_id}/draft", response_model=PointMessageOut)
def draft_message(incident_id: uuid.UUID, notice_id: uuid.UUID, session: DbSession):
    notice = _notice(session, incident_id, notice_id)
    facts, written_for = customer_message.build_facts(session, notice), customer_message.basis(notice.content)
    session.commit()  # slow call next: hold neither a row lock nor a pooled connection meanwhile
    text, model = customer_message.draft_message(facts, get_settings())
    notice = _notice(session, incident_id, notice_id, for_update=True)
    # Kept with the basis it was written for: if the notice changed meanwhile, the draft shows as outdated.
    notice.message_draft, notice.message_model, notice.message_draft_basis = text, model, written_for
    session.commit()
    return _out(session, notice)


@router.put("/{incident_id}/customer-messages/{notice_id}", response_model=PointMessageOut)
def edit_message(incident_id: uuid.UUID, notice_id: uuid.UUID, req: MessageIn, session: DbSession):
    notice = _notice(session, incident_id, notice_id, for_update=True)
    if req.content_basis != customer_message.basis(notice.content):
        raise AppError(
            409, ReasonCode.CONFLICT, "Thông báo của điểm giao này vừa đổi - tải lại trang, đọc lại các bữa rồi sửa"
        )
    text = req.text.strip()
    _refuse_other_customers(session, notice, text)
    if text != notice.message_draft:
        # QA wrote this while seeing the notice as it is now, so the text is current even if the draft wasn't.
        notice.message_draft, notice.message_model, notice.message_draft_basis = text, "qa", req.content_basis
    session.commit()
    return _out(session, notice)


@router.post("/{incident_id}/customer-messages/{notice_id}/approve", response_model=PointMessageOut)
def approve_message(
    incident_id: uuid.UUID, notice_id: uuid.UUID, req: ApproveIn, session: DbSession, principal: CurrentPrincipal
):
    notice = _notice(session, incident_id, notice_id, for_update=True)
    if not notice.message_draft:
        raise AppError(422, ReasonCode.VALIDATION_ERROR, "No message to approve")
    if req.text.strip() != notice.message_draft:  # another QA re-drafted it meanwhile
        raise AppError(409, ReasonCode.CONFLICT, "Lời nhắn vừa được soạn lại - tải lại trang và đọc bản mới")
    if notice.message_draft_basis != customer_message.basis(notice.content):
        raise AppError(409, ReasonCode.CONFLICT, "Thông báo của điểm giao này vừa đổi - soạn lại lời nhắn")
    _refuse_other_customers(session, notice, notice.message_draft)
    notice.message_final, notice.message_final_basis = notice.message_draft, notice.message_draft_basis
    notice.message_approved_by, notice.message_approved_at = principal.username, utcnow()
    append_audit(
        session,
        actor=principal.username,
        action="notice.message_approved",
        entity_type="recall_notice",
        entity_id=notice.id,
        payload={
            "incident": notice.incident_id,
            "sha256": hashlib.sha256(notice.message_final.encode()).hexdigest(),
            "model": notice.message_model,
            "text": notice.message_final,  # re-approval overwrites the column; the chain keeps every version
        },
    )
    session.commit()
    return _out(session, notice)
