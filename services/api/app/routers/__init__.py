# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""All routers, in one list. Business routers must come from
`internal_router`, `portal_router`, `sensor_router` or `admin_router` (default-deny)."""

from fastapi import APIRouter

from app.routers import (
    admin_core_status,
    admin_gateway,
    admin_outbox,
    admin_workflow,
    audit_verify,
    coldchain,
    complaint_text_parse,
    files,
    forms_and_drills,
    health,
    incident_customer_message,
    incident_reports,
    incidents,
    kitchen,
    lineage,
    master_data_read,
    portal,
    shift_summary,
    shipments,
    whoami,
)

# Open to any caller (health) or to any authenticated caller (whoami).
PUBLIC_ROUTERS: list[APIRouter] = [health.router, whoami.router]

# Role-gated routers. tests/unit/test_every_route_requires_role.py enforces this.
GATED_ROUTERS: list[APIRouter] = [
    files.internal,
    files.portal,
    lineage.router,
    master_data_read.router,
    kitchen.router,
    shipments.router,
    incidents.router,
    portal.router,
    coldchain.readings,
    coldchain.alerts,
    audit_verify.router,
    incident_reports.router,
    forms_and_drills.router,
    complaint_text_parse.router,
    incident_customer_message.router,
    shift_summary.router,
    admin_core_status.router,
    admin_workflow.router,
    admin_outbox.router,
    admin_gateway.router,
]
