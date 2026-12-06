# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""'Việc còn mở' for the director: what is still open right now, computed by SQL (no model, no day bound)."""

from sqlalchemy import Select, exists, func, select
from sqlalchemy.orm import Session

from app.models.coldchain import AlertStatus, ColdChainAlert
from app.models.enums import ComplaintStatus, IncidentStatus, ShipmentStatus
from app.models.incident import Complaint, Incident, IncidentCloseRequest, Lock, RecallNotice
from app.models.kitchen_and_customers import Asset, CustomerOrg, DeliveryPoint
from app.models.platform import AuditEvent
from app.models.shipment import Shipment

LIST_CAP = 50  # each list shows the oldest items; `total` says how many there are in all

STAGE_LABEL_VI = {
    "close_pending": "Chờ người duyệt đóng sự cố",
    "not_locked": "Chưa khóa nghi vấn",
    "report_unapproved": "Báo cáo chưa được phê duyệt",
    "ready_to_close": "Báo cáo đã duyệt, chưa đề nghị đóng",
}


def incident_stage(has_pending_close: bool, has_lock: bool, report_final: str | None) -> tuple[str, str]:
    """Where an open incident is stuck; the first matching step wins, in the order of the close flow."""
    if has_pending_close:
        stage = "close_pending"
    elif not has_lock:
        stage = "not_locked"
    elif report_final is None:
        stage = "report_unapproved"
    else:
        stage = "ready_to_close"
    return stage, STAGE_LABEL_VI[stage]


def _page(session: Session, query: Select, id_column, *order_by) -> dict:
    """Oldest-first rows capped at LIST_CAP, plus the uncapped count of the same filter."""
    total = session.scalar(select(func.count()).select_from(query.with_only_columns(id_column).subquery())) or 0
    rows = session.execute(query.order_by(*order_by).limit(LIST_CAP)).all()
    return {"total": total, "items": [dict(r._mapping) for r in rows]}


def _incidents(session: Session) -> dict:
    has_pending = exists().where(
        IncidentCloseRequest.incident_id == Incident.id, IncidentCloseRequest.status == "pending"
    )
    has_lock = exists().where(Lock.incident_id == Incident.id)  # any lock ever, released or not
    query = select(
        Incident.id,
        Incident.code,
        Incident.title,
        Incident.opened_at,
        Incident.report_final,
        has_pending.label("has_pending"),
        has_lock.label("has_lock"),
    ).where(Incident.status != IncidentStatus.CLOSED)
    page = _page(session, query, Incident.id, Incident.opened_at, Incident.code)
    items = []
    for r in page["items"]:
        stage, label = incident_stage(r["has_pending"], r["has_lock"], r["report_final"])
        items.append(
            {"id": r["id"], "code": r["code"], "title": r["title"], "opened_at": r["opened_at"]}
            | {"stage": stage, "stage_label": label}
        )
    return {"total": page["total"], "items": items}


def build_open_items(session: Session) -> dict:
    notices = (
        select(
            Incident.code.label("incident_code"),
            DeliveryPoint.name.label("delivery_point"),
            CustomerOrg.name.label("customer_org"),
            AuditEvent.at.label("issued_at"),  # a changed notice is issued again, under a new audit entry
        )
        .select_from(RecallNotice)
        .join(Incident, Incident.id == RecallNotice.incident_id)
        .join(AuditEvent, AuditEvent.seq == RecallNotice.audit_seq)
        .join(DeliveryPoint, DeliveryPoint.id == RecallNotice.delivery_point_id)
        .join(CustomerOrg, CustomerOrg.id == RecallNotice.customer_org_id)
        .where(RecallNotice.acknowledged_at.is_(None), Incident.status != IncidentStatus.CLOSED)
    )
    trucks = (
        select(Shipment.code, Shipment.service_date, Shipment.meal_slot, DeliveryPoint.name.label("delivery_point"))
        .join(DeliveryPoint, DeliveryPoint.id == Shipment.delivery_point_id)
        .where(Shipment.status == ShipmentStatus.HELD)
    )
    alerts = (
        select(
            Asset.name.label("asset_name"),
            Asset.code.label("asset_code"),
            ColdChainAlert.opened_at,
            ColdChainAlert.max_temp_c,
        )
        .join(Asset, Asset.id == ColdChainAlert.asset_id)
        .where(ColdChainAlert.status == AlertStatus.OPEN)
    )
    complaints = (
        select(
            Complaint.code,
            DeliveryPoint.name.label("delivery_point"),
            Complaint.created_at,
            Complaint.sla_due_at,
            # The sweep sets the flag only every few minutes; a due time already past is late too.
            (Complaint.sla_breached | func.coalesce(Complaint.sla_due_at < func.now(), False)).label("sla_breached"),
        )
        .join(DeliveryPoint, DeliveryPoint.id == Complaint.delivery_point_id)
        .where(Complaint.status == ComplaintStatus.OPEN)
    )
    return {
        "incidents": _incidents(session),
        "unacknowledged_notices": _page(session, notices, RecallNotice.id, AuditEvent.at, Incident.code),
        "held_trucks": _page(session, trucks, Shipment.id, Shipment.service_date, Shipment.code),
        "open_coldchain_alerts": _page(session, alerts, ColdChainAlert.id, ColdChainAlert.opened_at, Asset.code),
        "open_complaints": _page(session, complaints, Complaint.id, Complaint.created_at, Complaint.code),
    }
