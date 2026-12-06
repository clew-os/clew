# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Message to customers on an incident's hold/recall notices: draft (AI or template), edit, approve (QA).

Drafting is synchronous (one short local-model call, template on any problem). Only the approved
text reaches customers (portal notices). Approval is written to the audit chain with the text hash.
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
from app.core.errors import AppError
from app.core.reason_codes import ReasonCode
from app.core.settings import get_settings
from app.models.incident import Incident, Lock
from app.services import customer_message

router = internal_router(
    prefix="/api/v1/incidents", tags=["customer message"], dependencies=[Depends(require_any_role({"qa"}))]
)


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class ApproveIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000, description="The draft text QA read; 409 if it changed since")


class MessageOut(BaseModel):
    draft: str | None
    draft_model: str | None = Field(
        description="'template' when no AI text was used, 'qa' once QA edited it; else the model name"
    )
    approved: str | None
    approved_by: str | None
    approved_at: datetime | None


def _out(incident: Incident) -> MessageOut:
    return MessageOut(
        draft=incident.customer_message_draft,
        draft_model=incident.customer_message_model,
        approved=incident.customer_message_final,
        approved_by=incident.customer_message_approved_by,
        approved_at=incident.customer_message_approved_at,
    )


def _refuse_customer_names(session, text: str) -> None:
    found = customer_message.customer_names_in(session, text)
    if found:
        raise AppError(
            422,
            ReasonCode.VALIDATION_ERROR,
            f"Lời nhắn hiện cho mọi khách hàng có thông báo: bỏ tên {', '.join(found)}",
            details={"names": found},
        )


@router.get("/{incident_id}/customer-message", response_model=MessageOut)
def get_message(incident_id: uuid.UUID, session: DbSession):
    return _out(get_or_404(session, Incident, incident_id, "incident"))


@router.post("/{incident_id}/customer-message/draft", response_model=MessageOut)
def draft_message(incident_id: uuid.UUID, session: DbSession):
    incident = get_or_404(session, Incident, incident_id, "incident")
    locks = list(session.scalars(select(Lock).where(Lock.incident_id == incident.id)))
    facts = customer_message.build_facts(session, incident, locks)
    session.commit()  # slow call next: hold neither a row lock nor a pooled connection meanwhile
    text, model = customer_message.draft_message(facts, get_settings())
    incident = get_or_404(session, Incident, incident_id, "incident", for_update=True)
    incident.customer_message_draft, incident.customer_message_model = text, model
    session.commit()
    return _out(incident)


@router.put("/{incident_id}/customer-message", response_model=MessageOut)
def edit_message(incident_id: uuid.UUID, req: MessageIn, session: DbSession):
    incident = get_or_404(session, Incident, incident_id, "incident", for_update=True)
    text = req.text.strip()
    _refuse_customer_names(session, text)
    if text != incident.customer_message_draft:
        incident.customer_message_draft, incident.customer_message_model = text, "qa"
    session.commit()
    return _out(incident)


@router.post("/{incident_id}/customer-message/approve", response_model=MessageOut)
def approve_message(incident_id: uuid.UUID, req: ApproveIn, session: DbSession, principal: CurrentPrincipal):
    incident = get_or_404(session, Incident, incident_id, "incident", for_update=True)
    if not incident.customer_message_draft:
        raise AppError(422, ReasonCode.VALIDATION_ERROR, "No message to approve")
    if req.text.strip() != incident.customer_message_draft:  # another QA re-drafted it meanwhile
        raise AppError(409, ReasonCode.CONFLICT, "Lời nhắn vừa được soạn lại - tải lại trang và đọc bản mới")
    _refuse_customer_names(session, incident.customer_message_draft)
    incident.customer_message_final = incident.customer_message_draft
    incident.customer_message_approved_by, incident.customer_message_approved_at = principal.username, utcnow()
    append_audit(
        session,
        actor=principal.username,
        action="incident.customer_message_approved",
        entity_type="incident",
        entity_id=incident.id,
        payload={
            "sha256": hashlib.sha256(incident.customer_message_final.encode()).hexdigest(),
            "model": incident.customer_message_model,
            "text": incident.customer_message_final,  # re-approval overwrites the column; the chain keeps every version
        },
    )
    session.commit()
    return _out(incident)
