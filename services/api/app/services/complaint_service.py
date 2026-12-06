# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Complaints (internal channel; the portal channel reuses `create_complaint`) and
#3 cluster suggestions: plain SQL group-by, a SUGGESTION that QA confirms."""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.audit_hash_chain import append_audit
from app.core.business_time import service_date, utcnow
from app.core.database import get_or_404
from app.core.principal import Principal
from app.core.settings import get_settings
from app.models.enums import IncidentStatus
from app.models.incident import Complaint, Incident, IncidentComplaint
from app.models.kitchen_and_customers import CustomerOrg, DeliveryPoint
from app.schemas.incident import ComplaintIn
from app.services import lineage_query
from app.services.lineage_presenter import present
from app.services.lineage_query import NodeRef

SLA_HOURS = 24

CLUSTER_SQL = text(
    """
    SELECT si.batch_id, cb.batch_code, d.name AS dish,
           count(DISTINCT c.id) AS n_complaints, count(DISTINCT c.delivery_point_id) AS n_points,
           array_agg(DISTINCT c.id) AS complaint_ids
      FROM complaint c
      JOIN shipment sh ON sh.delivery_point_id = c.delivery_point_id
                      AND sh.service_date = c.service_date AND sh.meal_slot = c.meal_slot
      JOIN shipment_item si ON si.shipment_id = sh.id
      JOIN cooking_batch cb ON cb.id = si.batch_id
      JOIN dish d ON d.id = cb.dish_id
     WHERE c.status IN ('open', 'linked') AND c.created_at > now() - make_interval(hours => :window_h)
     GROUP BY si.batch_id, cb.batch_code, d.name
    HAVING count(DISTINCT c.delivery_point_id) >= :min_points
     ORDER BY n_points DESC, n_complaints DESC, cb.batch_code
     LIMIT 5
    """
)


def sla_due(session: Session, customer_org_id) -> datetime:
    override = get_settings().complaint_sla_override_minutes
    if override is not None:
        return utcnow() + timedelta(minutes=override)
    org = session.get(CustomerOrg, customer_org_id)
    return utcnow() + timedelta(hours=int((org.profile or {}).get("sla_hours", SLA_HOURS)))


def create_complaint(
    session: Session, principal: Principal, req: ComplaintIn, *, channel: str | None = None, file_ids=()
) -> Complaint:
    point = get_or_404(session, DeliveryPoint, req.delivery_point_id, "delivery point")
    seq = session.scalar(select(func.count()).select_from(Complaint)) + 1
    complaint = Complaint(
        code=f"PA-{service_date():%y%m%d}-{seq:03d}-{uuid.uuid4().hex[:3].upper()}",
        customer_org_id=point.customer_org_id,
        delivery_point_id=point.id,
        channel=channel or req.channel,
        service_date=req.service_date,
        meal_slot=req.meal_slot,
        affected_count=req.affected_count,
        description=req.description,
        reported_by=principal.username,
        sla_due_at=sla_due(session, point.customer_org_id),
        file_ids=list(file_ids),
    )
    session.add(complaint)
    session.flush()
    append_audit(
        session,
        actor=principal.username,
        action="complaint.created",
        entity_type="complaint",
        entity_id=complaint.id,
        payload={"code": complaint.code, "point": point.code},
    )
    session.commit()
    return complaint


def with_upstream(session: Session, rows) -> list[dict]:
    """Rows of (batch, counts, complaint ids) plus the lots, batches and suppliers behind each batch."""
    suggestions = []
    for row in rows:
        upstream = lineage_query.backward(session, NodeRef("batch", row.batch_id))
        nodes = [
            n
            for n in present(session, upstream)["nodes"]
            if n["type"] in ("lot", "batch", "supplier") and n["id"] != row.batch_id
        ]
        suggestions.append(
            {
                "batch_id": row.batch_id,
                "batch_code": row.batch_code,
                "dish": row.dish,
                "n_complaints": row.n_complaints,
                "n_points": row.n_points,
                "complaint_ids": list(row.complaint_ids),
                "upstream": nodes,
            }
        )
    return suggestions


def cluster_suggestions(session: Session, window_h: int, min_points: int) -> list[dict]:
    rows = session.execute(CLUSTER_SQL, {"window_h": window_h, "min_points": min_points}).all()
    suggestions = with_upstream(session, rows)
    # New complaints about a batch that already has a not-closed incident should join it, not open another.
    for suggestion in suggestions:
        found = session.execute(
            select(Incident.id, Incident.code)
            .join(IncidentComplaint, IncidentComplaint.incident_id == Incident.id)
            .where(
                IncidentComplaint.complaint_id.in_(suggestion["complaint_ids"]),
                Incident.status != IncidentStatus.CLOSED,
            )
            .order_by(Incident.opened_at.desc())
            .limit(1)
        ).first()
        if found:
            suggestion["open_incident_id"], suggestion["open_incident_code"] = found
    return suggestions


INCIDENT_SUSPECTS_SQL = text(
    """
    SELECT si.batch_id, cb.batch_code, d.name AS dish,
           count(DISTINCT c.id) AS n_complaints, count(DISTINCT c.delivery_point_id) AS n_points,
           array_agg(DISTINCT c.id) AS complaint_ids
      FROM incident_complaint ic
      JOIN complaint c ON c.id = ic.complaint_id
      JOIN shipment sh ON sh.delivery_point_id = c.delivery_point_id
                      AND sh.service_date = c.service_date AND sh.meal_slot = c.meal_slot
      JOIN shipment_item si ON si.shipment_id = sh.id
      JOIN cooking_batch cb ON cb.id = si.batch_id
      JOIN dish d ON d.id = cb.dish_id
     WHERE ic.incident_id = :incident_id
     GROUP BY si.batch_id, cb.batch_code, d.name
     ORDER BY n_points DESC, n_complaints DESC, cb.batch_code
     LIMIT 20
    """
)


def incident_suspects(session: Session, incident_id: uuid.UUID) -> list[dict]:
    """Batches on the shipments the incident's own complaints are about: no time window, no minimum."""
    rows = session.execute(INCIDENT_SUSPECTS_SQL, {"incident_id": incident_id}).all()
    return with_upstream(session, rows)
