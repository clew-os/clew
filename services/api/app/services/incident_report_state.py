# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""An approved incident report describes one state of the incident. When that state changes
(more suspects locked, more complaints attached) or the approver rejects the close, the
approval is withdrawn so QA can update the text and approve it again before a new close request.
The old text stays as the draft; its hash stays in the audit chain from the first approval.

The same goes for the approved message to customers when more suspects are locked: it named
the meals and actions of the earlier lock, so it leaves the portal until QA approves it again.
"""

import hashlib

from sqlalchemy.orm import Session

from app.core.audit_hash_chain import append_audit
from app.models.incident import Incident


def reopen_report(session: Session, incident: Incident, actor: str, reason: str) -> bool:
    """Withdraw the report approval, if there is one. Returns whether anything changed."""
    if incident.report_final is None:
        return False
    old_sha = hashlib.sha256(incident.report_final.encode()).hexdigest()
    incident.report_draft = incident.report_final
    incident.report_final = None
    incident.report_approved_by = incident.report_approved_at = None
    append_audit(
        session,
        actor=actor,
        action="incident.report_reopened",
        entity_type="incident",
        entity_id=incident.id,
        payload={"reason": reason, "previous_sha256": old_sha},
    )
    return True


def withdraw_customer_message(session: Session, incident: Incident, actor: str, reason: str) -> bool:
    """Take the approved customer message off the portal, if there is one. Returns whether anything changed."""
    if incident.customer_message_final is None:
        return False
    old_sha = hashlib.sha256(incident.customer_message_final.encode()).hexdigest()
    incident.customer_message_final = None
    incident.customer_message_approved_by = incident.customer_message_approved_at = None
    append_audit(
        session,
        actor=actor,
        action="incident.customer_message_withdrawn",
        entity_type="incident",
        entity_id=incident.id,
        payload={"reason": reason, "previous_sha256": old_sha},
    )
    return True
