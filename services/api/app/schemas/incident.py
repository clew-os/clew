# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Requests and responses for complaints, incidents, locks and close requests."""

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import ComplaintChannel, MealSlot


class _Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ComplaintIn(BaseModel):
    delivery_point_id: uuid.UUID
    channel: ComplaintChannel = ComplaintChannel.CSKH
    service_date: date
    meal_slot: MealSlot
    affected_count: int = Field(0, ge=0, le=100000)
    description: str = Field("", max_length=2000)


class ComplaintOut(_Read):
    """`file_ids` is empty for callers without a customer-photo role (see authorization.sees_customer_photos)."""

    id: uuid.UUID
    code: str
    customer_org_id: uuid.UUID
    delivery_point_id: uuid.UUID
    channel: str
    service_date: date
    meal_slot: str
    affected_count: int
    description: str
    status: str
    reported_by: str
    sla_due_at: datetime
    sla_breached: bool
    created_at: datetime
    file_ids: list[uuid.UUID] = Field(default_factory=list, description="Photos sent with the complaint")

    @classmethod
    def for_viewer(cls, complaint, *, photos: bool) -> "ComplaintOut":
        out = cls.model_validate(complaint)
        return out if photos else out.model_copy(update={"file_ids": []})


class ClusterSuggestion(BaseModel):
    batch_id: uuid.UUID
    batch_code: str
    dish: str
    n_complaints: int
    n_points: int
    complaint_ids: list[uuid.UUID]
    upstream: list[dict[str, Any]] = Field(description="Lots and intermediate batches behind this batch")
    open_incident_id: uuid.UUID | None = Field(None, description="Not-closed incident that already holds some of them")
    open_incident_code: str | None = None


class SuspectRef(BaseModel):
    type: Literal["batch", "lot", "supplier"]
    id: uuid.UUID


class IncidentIn(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    complaint_ids: list[uuid.UUID] = []


class AttachComplaintsIn(BaseModel):
    complaint_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


class ConfirmSuspectsIn(BaseModel):
    nodes: list[SuspectRef] = Field(min_length=1)
    lock_lots: bool = True


class LockOut(_Read):
    id: uuid.UUID
    target_type: str
    target_id: uuid.UUID
    active: bool
    created_by: str
    created_at: datetime
    released_by: str | None
    released_at: datetime | None


class ReportIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class CloseRequestIn(BaseModel):
    note: str = Field("", max_length=2000)


class RejectCloseIn(BaseModel):
    """Rejecting needs a reason the requester can act on."""

    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class CloseRequestOut(_Read):
    id: uuid.UUID
    incident_id: uuid.UUID
    requested_by: str
    requested_at: datetime
    note: str
    status: str
    decided_by: str | None
    decided_at: datetime | None
    decision_note: str | None = None


class IncidentOut(_Read):
    id: uuid.UUID
    code: str
    title: str
    status: str
    suspects: list[dict[str, Any]]
    opened_by: str
    opened_at: datetime
    closed_at: datetime | None
    escalated: bool
    process_instance_id: str | None
    report_draft: str | None = None
    report_model: str | None = None
    report_final: str | None = None
    report_approved_by: str | None = None
    report_approved_at: datetime | None = None


class IncidentDetailOut(IncidentOut):
    server_now: datetime
    complaints: list[ComplaintOut]
    locks: list[LockOut]
    close_requests: list[CloseRequestOut]
    notices: list[dict[str, Any]]
    shipments: list[dict[str, Any]]


class LockResultOut(BaseModel):
    incident: IncidentOut
    targets: list[str]
    held_shipments: list[uuid.UUID]
    already_dispatched: list[uuid.UUID]
    delivery_points: list[uuid.UUID]
    audit_head: dict[str, Any]
    elapsed_ms: int
    truncated: bool = False
